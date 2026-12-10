"""API models against groundex on one GPU, with cost per document (EXPERIMENTS.md: 20261210-api-references).

    python scripts/api_references.py run --real-items <22 real items.jsonl> --out-dir results/runs/20261210-api-references \
        --env-file ../../.env
    python scripts/api_references.py report --real-items <22 real items.jsonl> \
        --runs results/runs/20261210-api-references --out results/api_references.json

Every model gets groundex's prompt (groundex.prompt.messages) through OpenRouter at temperature 0, top_p 1, seed 0 and
at most 2,048 output tokens, with reasoning switched off. A one-item pilot per model, on a generated item of seed 9
(not an evaluation set, never scored), picks the first reasoning setting the model accepts: reasoning off; effort
minimal; effort low with at most 4,096 output tokens. Replies are scored by groundex.score like every evaluation.
Cost per document is OpenRouter's reported cost per reply; when a reply carries none, its tokens at the catalog
prices read at the start of the run (saved with the results). The run stops before any new request once the measured
spend reaches --stop-usd; models run cheapest first, so a stop leaves the most models done.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import gzip
import json
import os
import random
import statistics
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.client import ChatClient, load_env  # noqa: E402
from groundex.generate import generate  # noqa: E402
from groundex.prompt import messages  # noqa: E402
from groundex.score import aggregate, score_item  # noqa: E402

OPENROUTER = "https://openrouter.ai/api/v1"
# fixed at registration; the seed-4 set only for the eight priced at or under $0.25 / $1.25 per million tokens
MODELS = [
    "openai/gpt-5.6-terra",
    "openai/gpt-5.6-luna",
    "google/gemini-3.8-flash",
    "anthropic/claude-haiku-5.5",
    "deepseek/deepseek-v4.1-flash",
    "openai/gpt-oss-120b",
    "qwen/qwen3.5-9b",
    "google/gemma-4-31b-it",
    "mistralai/mistral-small-2603",
    "meta-llama/llama-4-scout",
]
SEED4_MAX_PRICE = (0.25, 1.25)
SETTINGS = [
    {"name": "reasoning off", "extra": {"reasoning": {"enabled": False}}, "max_tokens": 2048},
    {"name": "effort minimal", "extra": {"reasoning": {"effort": "minimal"}}, "max_tokens": 2048},
    {"name": "effort low", "extra": {"reasoning": {"effort": "low"}}, "max_tokens": 4096},
]
# groundex on one L4 (results/runs/20261207-local-feasibility/l4-bf16/feasibility.json), at Modal's listed L4 price
L4_USD_PER_S = 0.000206
L4_RUN = "results/runs/20261207-local-feasibility/l4-bf16/feasibility.json"


def slug(model: str) -> str:
    return model.replace("/", "_")


def jsonl(path: Path) -> list[dict[str, Any]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def catalog() -> dict[str, tuple[float, float]]:
    req = urllib.request.Request(OPENROUTER + "/models", headers={"User-Agent": "groundex-eval"})
    data = json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8"))["data"]
    out = {}
    for m in data:
        p = m.get("pricing") or {}
        try:
            out[m["id"]] = (float(p.get("prompt", 0)) * 1e6, float(p.get("completion", 0)) * 1e6)
        except (TypeError, ValueError):
            continue
    return out


def reply_cost(usage: dict[str, Any], price: tuple[float, float]) -> tuple[float, str]:
    if isinstance(usage.get("cost"), (int, float)):
        return float(usage["cost"]), "reported"
    return (usage.get("prompt_tokens", 0) * price[0] + usage.get("completion_tokens", 0) * price[1]) / 1e6, "catalog"


class Spend:
    def __init__(self, start: float, stop: float):
        self.total, self.stop, self.lock = start, stop, threading.Lock()

    def add(self, usd: float) -> None:
        with self.lock:
            self.total += usd

    def ok(self) -> bool:
        with self.lock:
            return self.total < self.stop


def call(chat: ChatClient, item: dict[str, Any], model: str, setting: dict[str, Any]) -> dict[str, Any]:
    t0 = time.time()
    res = chat.complete(
        messages(item),
        model,
        temperature=0,
        top_p=1,
        seed=0,
        max_tokens=setting["max_tokens"],
        usage={"include": True},
        **setting["extra"],
    )
    return {"id": item["id"], **res, "latency_s": round(time.time() - t0, 2), "setting": setting["name"]}


def pilot(chat: ChatClient, model: str, item: dict[str, Any], prices: dict, spend: Spend) -> dict[str, Any]:
    tried = []
    for s in SETTINGS:
        try:
            rec = call(chat, item, model, s)
        except RuntimeError as e:
            tried.append({"setting": s["name"], "error": str(e)[:300]})
            continue
        spend.add(reply_cost(rec.get("usage", {}), prices.get(model, (0, 0)))[0])
        good = bool(rec["text"].strip()) and rec.get("finish_reason") != "length"
        tried.append(
            {
                "setting": s["name"],
                "finish_reason": rec.get("finish_reason"),
                "chars": len(rec["text"]),
                "usage": rec.get("usage", {}),
                "accepted": good,
            }
        )
        if good:
            return {"setting": s, "tried": tried}
    return {"setting": None, "tried": tried}


def run_set(chat, model, items, setting, path: Path, prices, spend: Spend, workers: int) -> dict[str, Any]:
    done = {r["id"] for r in jsonl(path)} if path.exists() else set()
    todo = [it for it in items if it["id"] not in done]
    stopped = False
    with open(path, "a", encoding="utf-8", newline="\n") as fh, cf.ThreadPoolExecutor(workers) as pool:
        futures = {}
        for it in todo:
            if not spend.ok():
                stopped = True
                break
            futures[pool.submit(call, chat, it, model, setting)] = it
            while len(futures) >= workers * 2:  # keep the queue short so the spend check stays current
                fin, _ = cf.wait(futures, return_when=cf.FIRST_COMPLETED)
                for f in fin:
                    write(f, futures.pop(f), fh, model, prices, spend)
        for f in cf.as_completed(list(futures)):
            write(f, futures.pop(f), fh, model, prices, spend)
    return {"stopped_by_spend": stopped, "requested": len(todo)}


def write(fut, item, fh, model, prices, spend: Spend) -> None:
    try:
        rec = fut.result()
    except RuntimeError as e:
        rec = {"id": item["id"], "text": "", "error": str(e)[:300]}
    cost, how = reply_cost(rec.get("usage", {}), prices.get(model, (0, 0)))
    rec["cost_usd"], rec["cost_source"] = round(cost, 8), how
    spend.add(cost)
    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    fh.flush()


def cmd_run(args: argparse.Namespace) -> int:
    load_env(args.env_file)
    chat = ChatClient(OPENROUTER, os.environ.get("OPENROUTER_API_KEY"), timeout=300.0, max_retries=4)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    prices_path = out / "catalog-prices.json"
    if prices_path.exists():
        prices = {k: tuple(v) for k, v in json.loads(prices_path.read_text(encoding="utf-8")).items()}
    else:
        allp = catalog()
        prices = {m: allp[m] for m in MODELS if m in allp}
        prices_path.write_text(json.dumps(prices, indent=1), encoding="utf-8")
    missing = [m for m in MODELS if m not in prices]
    if missing:
        sys.exit(f"not in the OpenRouter catalog: {missing}")
    real = jsonl(Path(args.real_items))
    seed4 = generate("eval", 4, 500)
    pilot_item = generate("eval", 9, 1)[0]
    # spend so far (a resumed run counts what it already paid)
    start = 0.0
    for p in out.glob("*/*.jsonl"):
        start += sum(r.get("cost_usd", 0) for r in jsonl(p))
    for p in out.glob("*/pilot.json"):
        start += sum(
            reply_cost(t.get("usage", {}), prices[p.parent.name.replace("_", "/", 1)])[0]
            for t in json.loads(p.read_text(encoding="utf-8"))["tried"]
            if "usage" in t
        )
    spend = Spend(start, args.stop_usd)
    order = sorted(MODELS, key=lambda m: prices[m][0] + 4 * prices[m][1])  # cheapest first
    log = {"order": order, "stop_usd": args.stop_usd, "start_usd": round(start, 6), "models": {}}
    for m in order:
        d = out / slug(m)
        d.mkdir(exist_ok=True)
        pp = d / "pilot.json"
        if pp.exists():
            pil = json.loads(pp.read_text(encoding="utf-8"))
        else:
            if not spend.ok():
                log["models"][m] = {"skipped": "spend stop"}
                continue
            pil = pilot(chat, m, pilot_item, prices, spend)
            pp.write_text(json.dumps(pil, indent=1, ensure_ascii=False), encoding="utf-8")
        if not pil["setting"]:
            log["models"][m] = {"pilot": "no setting accepted"}
            print(m, "pilot: no setting accepted", flush=True)
            continue
        sets = {"real": real}
        if prices[m][0] <= SEED4_MAX_PRICE[0] and prices[m][1] <= SEED4_MAX_PRICE[1]:
            sets["seed4"] = seed4
        log["models"][m] = {"setting": pil["setting"]["name"], "sets": {}}
        for name, items in sets.items():
            r = run_set(chat, m, items, pil["setting"], d / f"{name}.jsonl", prices, spend, args.workers)
            log["models"][m]["sets"][name] = r
            print(m, name, r, f"spend ${spend.total:.4f}", flush=True)
    log["end_usd"] = round(spend.total, 6)
    (out / "run-log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    print("measured spend", round(spend.total, 4), flush=True)
    return 0


def metrics_for(items: list[dict[str, Any]], recs: list[dict[str, Any]]) -> dict[str, Any]:
    by_id = {r["id"]: r for r in recs}
    scored = [score_item(it, by_id[it["id"]].get("text") or "") for it in items if it["id"] in by_id]
    m = aggregate(scored)
    costs = [by_id[it["id"]].get("cost_usd", 0.0) for it in items if it["id"] in by_id]
    lat = [by_id[it["id"]]["latency_s"] for it in items if it["id"] in by_id and "latency_s" in by_id[it["id"]]]
    usage = [by_id[it["id"]].get("usage", {}) for it in items if it["id"] in by_id]
    reasoning = sum(((u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0) for u in usage)
    keep = ("strict_f1", "value_f1", "doc_exact_rate", "hallucination_rate", "json_ok_rate")
    return {
        **{k: m.get(k) for k in keep},
        "documents": len(items),
        "replies": len(scored),
        "documents_exact": sum(1 for r in scored if r["exact"]),
        "doc_exact_unrounded": sum(1 for r in scored if r["exact"]) / len(scored) if scored else None,
        "errors": sum(1 for r in recs if r.get("error")),
        "empty": sum(1 for r in recs if not (r.get("text") or "").strip()),
        "cut_off": sum(1 for r in recs if r.get("finish_reason") == "length"),
        "cost_usd": round(sum(costs), 6),
        "cost_per_document_usd": round(sum(costs) / len(costs), 7) if costs else None,
        "cost_sources": sorted({by_id[it["id"]].get("cost_source", "") for it in items if it["id"] in by_id}),
        "median_latency_s": round(statistics.median(lat), 2) if lat else None,
        "prompt_tokens": sum(u.get("prompt_tokens", 0) for u in usage),
        "completion_tokens": sum(u.get("completion_tokens", 0) for u in usage),
        "reasoning_tokens": reasoning,
    }


EVAL_ONLY_FAMILIES = {"insurance_claim", "utility_bill"}
GROUNDEX_SEED4 = "results/runs/20261205-eval-fresh-s4/sftv3/replies-55533f0b2453.jsonl"


def posthoc_seed4(runs: Path, items: list[dict[str, Any]]) -> dict[str, Any]:
    """Added after the results (not registered): each model against groundex's H100 replies on the same 500 seed-4
    documents, paired by document: the difference in document exact with a bootstrap interval over documents
    (10,000 resamples, seed 7), the documents only one of the two gets right, and document exact on the 8 training
    families and on the 2 families groundex never trained on."""
    g = {r["id"]: r.get("text") or "" for r in jsonl(Path(GROUNDEX_SEED4))}
    g_ok = {it["id"]: score_item(it, g[it["id"]])["exact"] for it in items}
    fam = {it["id"]: it["family"] for it in items}
    ids = [it["id"] for it in items]
    by_id = {it["id"]: it for it in items}

    def split(ok: dict[str, bool]) -> dict[str, Any]:
        tr = [i for i in ids if fam[i] not in EVAL_ONLY_FAMILIES]
        ev = [i for i in ids if fam[i] in EVAL_ONLY_FAMILIES]
        return {
            "training_families": [sum(ok[i] for i in tr), len(tr)],
            "eval_only_families": [sum(ok[i] for i in ev), len(ev)],
        }

    out: dict[str, Any] = {
        "note": "post hoc (added after the results, not registered); seed 4 comes from groundex's own document "
        "generator (its layouts never appear in training, and 2 of its 10 families never do)",
        "groundex": split(g_ok),
        "models": {},
    }
    for m in MODELS:
        p = runs / slug(m) / "seed4.jsonl.gz"
        if not p.exists():
            p = runs / slug(m) / "seed4.jsonl"
        if not p.exists():
            continue
        r = {x["id"]: x.get("text") or "" for x in jsonl(p)}
        m_ok = {i: score_item(by_id[i], r[i])["exact"] for i in ids}
        diffs = [int(g_ok[i]) - int(m_ok[i]) for i in ids]
        rng = random.Random(7)
        boots = sorted(sum(rng.choice(diffs) for _ in ids) / len(ids) for _ in range(10000))
        out["models"][m] = {
            "groundex_minus_model_doc_exact": round(sum(diffs) / len(ids), 4),
            "ci95": [round(boots[249], 4), round(boots[9749], 4)],
            "only_groundex_right": sum(1 for i in ids if g_ok[i] and not m_ok[i]),
            "only_model_right": sum(1 for i in ids if m_ok[i] and not g_ok[i]),
            **split(m_ok),
        }
    return out


def cmd_report(args: argparse.Namespace) -> int:
    runs = Path(args.runs)
    real = jsonl(Path(args.real_items))
    seed4 = generate("eval", 4, 500)
    prices = json.loads((runs / "catalog-prices.json").read_text(encoding="utf-8"))
    out: dict[str, Any] = {
        "what": "API models through OpenRouter against groundex on one GPU, same prompt and scorer (20261210-api-references)",
        "settings": "groundex's prompt, temperature 0, top_p 1, seed 0, at most 2,048 output tokens, reasoning off "
        "where the model accepts it (pilot per model; the setting used is listed)",
        "catalog_prices_usd_per_million": prices,
        "models": {},
    }
    total = 0.0
    for m in MODELS:
        d = runs / slug(m)
        pil = json.loads((d / "pilot.json").read_text(encoding="utf-8")) if (d / "pilot.json").exists() else None
        entry: dict[str, Any] = {"setting": (pil or {}).get("setting", {}) and pil["setting"]["name"]}
        if pil:
            entry["pilot_tried"] = [{k: v for k, v in t.items() if k != "usage"} for t in pil["tried"]]
            total += sum(reply_cost(t.get("usage", {}), tuple(prices[m]))[0] for t in pil["tried"] if "usage" in t)
        for name, items in (("real", real), ("seed4", seed4)):
            p = d / f"{name}.jsonl"
            if not p.exists():
                p = d / f"{name}.jsonl.gz"
            if p.exists():
                recs = jsonl(p)
                entry[name] = metrics_for(items, recs)
                total += entry[name]["cost_usd"]
        out["models"][m] = entry
    l4 = json.loads(Path(L4_RUN).read_text(encoding="utf-8"))
    out["groundex_on_one_l4"] = {
        "source": L4_RUN,
        "price_usd_per_s": L4_USD_PER_S,
        "note": "the evaluation passes ran with 16 requests in flight (modal_jobs/local_feasibility.py, "
        "workers=16); GPU time only at Modal's listed L4 price, model load (315 s), CPU and memory excluded; "
        "BF16 on an L4 gives slightly different replies from the H100 evaluation",
        "seed4": {
            **{k: l4["seed4"][k] for k in ("strict_f1", "value_f1", "doc_exact_rate", "hallucination_rate")},
            "cost_per_document_usd": round(l4["seed4"]["eval_s"] * L4_USD_PER_S / 500, 7),
        },
        "real": {
            **{k: l4["real"][k] for k in ("strict_f1", "value_f1", "doc_exact_rate", "hallucination_rate")},
            "cost_per_document_usd": round(l4["real"]["eval_s"] * L4_USD_PER_S / 22, 7),
        },
    }
    out["groundex_on_one_l4"]["seed4_cost_per_document_usd_at_8_in_flight"] = round(
        60 * L4_USD_PER_S / l4["throughput_8_in_flight_docs_per_min"], 7
    )  # the separate 100-item throughput test at 8 requests in flight
    out["posthoc_seed4"] = posthoc_seed4(runs, seed4)
    out["measured_spend_usd"] = round(total, 4)
    Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(
        json.dumps(
            {
                m: {s: (e.get(s) or {}).get("doc_exact_rate") for s in ("real", "seed4")}
                for m, e in out["models"].items()
            },
            indent=1,
        )
    )
    print("measured spend", out["measured_spend_usd"])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--real-items", required=True)
    r.add_argument("--out-dir", required=True)
    r.add_argument("--env-file", default="")
    r.add_argument("--stop-usd", type=float, default=5.50)
    r.add_argument("--workers", type=int, default=8)
    p = sub.add_parser("report")
    p.add_argument("--real-items", required=True)
    p.add_argument("--runs", required=True)
    p.add_argument("--out", required=True)
    args = ap.parse_args()
    return cmd_run(args) if args.cmd == "run" else cmd_report(args)


if __name__ == "__main__":
    raise SystemExit(main())
