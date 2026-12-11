"""Labels for the 41 judged public documents from two model families (results/EXPERIMENTS.md, 20261211-extra-labels).

    python scripts/extra_labels.py label --labeller gemini|nemotron --items <items.jsonl> --out <replies.jsonl> \
        [--env-file <.env>]
    python scripts/extra_labels.py report --out results/extra_labels.json

Each labeller gets groundex's prompt (groundex.prompt.messages) with the document and its field list, never a reply
or verdict: temperature 0, at most 8,192 output tokens, one retry when the reply does not parse. A field is agreed when
both labellers return null, or both return values that groundex.score.value_matches accepts (Gemini's value as the
reference); every other field is contested and left out. Both models' saved replies are then scored on the agreed
fields: a stated field is fully right when the value matches and the quote passes the registered quote check
(groundex.rewards._quoted_verbatim and _value_in_evidence); an unstated field when the reply gives null; every field of
a reply that does not parse counts as not fully right. Keys come from the --env-file and are never printed.

Items: the 27 and the 14 as run; without our working copy the script reads the published files
(results/runs/20261210-apps-panel/items-published.jsonl, results/runs/20261207-public-docs/
public-items-published.jsonl.gz), where 8 documents that may not be redistributed are pointers: rebuild them from
source_url and check sha256 first (load_items stops on a pointer). The 22 (labels only): --real-items, the
dataset's real/items.jsonl.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import gzip
import json
import os
import random
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.client import ChatClient, load_env  # noqa: E402
from groundex.core import MAX_EVIDENCE_CHARS  # noqa: E402
from groundex.prompt import messages  # noqa: E402
from groundex.quote_check import check  # noqa: E402
from groundex.rewards import _quoted_verbatim, _value_in_evidence  # noqa: E402
from groundex.score import compact_map, parse_reply, read_prediction, value_matches  # noqa: E402

HERE = Path(__file__).resolve().parent.parent
RUN = HERE / "results" / "runs" / "20261211-extra-labels"
WORK = HERE.parent.parent / "work" / "runs"
LABELLERS = {
    "gemini": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "google/gemini-3.1-pro-preview"),
    "nemotron": ("https://api.tokenfactory.nebius.com/v1", "NEBIUS_API_KEY", "nvidia/Nemotron-3-Ultra-550b-a55b"),
}
NEBIUS_PRICE = (1.0, 3.0)  # USD per million tokens (prompt, completion), Token Factory's model list, 2026-12-11


def _items_file(work: Path, published: Path) -> Path:
    return work if work.exists() else published


SETS = {  # set -> (items, base replies, groundex replies)
    "apps27": (
        _items_file(
            WORK / "20261210-apps-panel" / "items.jsonl",
            HERE / "results/runs/20261210-apps-panel/items-published.jsonl",
        ),
        HERE / "results/runs/20261210-apps-panel/apps-panel-base/apps/replies-30c8acedc450.jsonl",
        HERE / "results/runs/20261210-apps-panel/apps-panel-groundex/apps/replies-46975c48adf4.jsonl",
    ),
    "public14": (
        _items_file(
            WORK / "20261210-apps-panel" / "old-items.jsonl",
            HERE / "results/runs/20261207-public-docs/public-items-published.jsonl.gz",
        ),
        HERE / "results/runs/20261207-public-docs/base-public/public/replies-30c8acedc450.jsonl.gz",
        HERE / "results/runs/20261207-public-docs/groundex-public/public/replies-46975c48adf4.jsonl.gz",
    ),
}
REAL22 = WORK / "20261205-real-sources" / "items-v2.jsonl"
GEMINI_REAL22 = HERE / "results/runs/20261210-label-audit/replies.jsonl.gz"


def jsonl(path: Path) -> list[dict[str, Any]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_items(path: Path) -> list[dict[str, Any]]:
    items = jsonl(path)
    pointers = [it["id"] for it in items if not it.get("document")]
    if pointers:
        sys.exit(f"{path}: rebuild these documents from source_url and check sha256 first: {pointers}")
    return items


# ---------------------------------------------------------------------------------------------------------- label
def cmd_label(args: argparse.Namespace) -> int:
    load_env(args.env_file)
    base, key_env, model = LABELLERS[args.labeller]
    chat = ChatClient(base, os.environ.get(key_env), timeout=600.0, max_retries=4)
    items = jsonl(Path(args.items))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {r["id"] for r in jsonl(out)} if out.exists() else set()
    extra = {"usage": {"include": True}} if args.labeller == "gemini" else {}

    def one(it: dict[str, Any]) -> dict[str, Any]:
        rec: dict[str, Any] = {"id": it["id"], "labeller": model, "attempts": []}
        for _ in range(2):
            try:
                res = chat.complete(messages(it), model, temperature=0, max_tokens=8192, **extra)
            except RuntimeError as e:
                rec["attempts"].append({"error": str(e)[:300]})
                continue
            ok = parse_reply(res["text"]) is not None
            rec["attempts"].append(
                {
                    "text": res["text"],
                    "usage": res.get("usage", {}),
                    "finish_reason": res.get("finish_reason"),
                    "parsed": ok,
                }
            )
            if ok:
                rec["text"] = res["text"]
                break
        return rec

    todo = [it for it in items if it["id"] not in done]
    with cf.ThreadPoolExecutor(args.workers) as pool, open(out, "a", encoding="utf-8", newline="\n") as fh:
        for rec in pool.map(one, todo):
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            print(rec["id"], "ok" if rec.get("text") else "NO ANSWER", flush=True)
    return 0


# ---------------------------------------------------------------------------------------------------------- report
def label_values(item: dict[str, Any], text: str | None) -> dict[str, Any] | None:
    """field -> value (None for null) from a labeller's reply; None when the reply does not parse."""
    obj = parse_reply(text or "")
    if obj is None:
        return None
    return {f["name"]: read_prediction(obj, f["name"])[0] for f in item["fields"]}


def agreed_fields(item: dict[str, Any], a: dict[str, Any] | None, b: dict[str, Any] | None) -> dict[str, Any]:
    """field -> agreed value (None = not stated) for the fields both labellers agree on."""
    out: dict[str, Any] = {}
    if a is None or b is None:
        return out
    for f in item["fields"]:
        va, vb = a.get(f["name"]), b.get(f["name"])
        if va is None and vb is None:
            out[f["name"]] = None
        elif va is not None and vb is not None and value_matches(f["type"], vb, va):
            out[f["name"]] = va
    return out


def field_verdicts(item: dict[str, Any], reply: str, agreed: dict[str, Any]) -> list[dict[str, Any]]:
    obj = parse_reply(reply or "")
    compact_doc = compact_map(item["document"])[0]
    rows = []
    for f in item["fields"]:
        if f["name"] not in agreed:
            continue
        gold = agreed[f["name"]]
        if obj is None:
            rows.append(
                {
                    "field": f["name"],
                    "stated": gold is not None,
                    "full": False,
                    "value_ok": False,
                    "answered": False,
                    "parsed": False,
                }
            )
            continue
        value, evidence = read_prediction(obj, f["name"])
        if gold is None:
            rows.append(
                {
                    "field": f["name"],
                    "stated": False,
                    "full": value is None,
                    "value_ok": value is None,
                    "answered": value is not None,
                    "parsed": True,
                }
            )
            continue
        v_ok = value is not None and value_matches(f["type"], value, gold)
        q_ok = (
            value is not None
            and _quoted_verbatim(evidence, compact_doc)
            and isinstance(evidence, str)
            and _value_in_evidence(f["type"], value, evidence, f.get("options"))
        )
        rows.append(
            {
                "field": f["name"],
                "stated": True,
                "full": bool(v_ok and q_ok),
                "value_ok": bool(v_ok),
                "answered": value is not None,
                "parsed": True,
            }
        )
    return rows


def summary(per_doc: dict[str, dict[str, list[dict[str, Any]]]], docs: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {"documents": len(docs)}
    for m in ("base", "groundex"):
        rows = [r for d in docs for r in per_doc[d][m]]
        stated = [r for r in rows if r["stated"]]
        unstated = [r for r in rows if not r["stated"]]
        out[m] = {
            "fields": len(rows),
            "fully_right": sum(r["full"] for r in rows),
            "fully_right_share": round(sum(r["full"] for r in rows) / len(rows), 4) if rows else None,
            "stated_fields": len(stated),
            "stated_value_right": sum(r["value_ok"] for r in stated),
            "unstated_fields": len(unstated),
            "unstated_answered": sum(r["answered"] for r in unstated),
            "documents_all_agreed_fields_fully_right": sum(
                1 for d in docs if per_doc[d][m] and all(r["full"] for r in per_doc[d][m])
            ),
        }
    rng = random.Random(7)

    def share(sample: list[str], m: str) -> float:
        a = sum(sum(r["full"] for r in per_doc[d][m]) for d in sample)
        b = sum(len(per_doc[d][m]) for d in sample)
        return a / b if b else 0.0

    diffs = sorted(
        share(s, "groundex") - share(s, "base") for s in ([rng.choice(docs) for _ in docs] for _ in range(10000))
    )
    out["difference_fully_right_share"] = {
        "point": round(share(docs, "groundex") - share(docs, "base"), 4),
        "ci95": [round(diffs[249], 4), round(diffs[9749], 4)],
        "resamples": 10000,
        "unit": "document",
        "seed": 7,
    }
    return out


def usage_cost(recs: list[dict[str, Any]], labeller: str) -> float:
    total = 0.0
    for r in recs:
        for a in r.get("attempts", []):
            u = a.get("usage") or {}
            if labeller == "gemini":
                total += float(u.get("cost") or 0)
            else:
                total += (
                    u.get("prompt_tokens", 0) * NEBIUS_PRICE[0] + u.get("completion_tokens", 0) * NEBIUS_PRICE[1]
                ) / 1e6
    return round(total, 4)


OVER_CAP = f"quote longer than {MAX_EVIDENCE_CHARS} characters"  # the quote check's reason


def posthoc() -> dict[str, Any]:
    """Added after the results (not registered): why the 27 newer documents differ from the open judges' reading.
    (a) the registered scoring without the three SEC Form 4 documents, whose groundex replies do not parse; (b) the
    quote check's reasons for every answered field sent to review (groundex.quote_check); (c) the scoring with only
    the 200-character cap on quotes lifted (every other rule of the quote check kept, the 4-character minimum
    included); (d) every answered field's quote: how many are in the document whatever their length, and how many
    of the quotes over the cap are."""
    out: dict[str, Any] = {"note": "post hoc, added after the results; not registered"}
    for name, (items_path, base_path, gx_path) in SETS.items():
        items = load_items(items_path)
        labs = {lab: {r["id"]: r for r in jsonl(RUN / f"{lab}-{name}.jsonl")} for lab in LABELLERS}
        reps = {
            "base": {r["id"]: r.get("text") or "" for r in jsonl(base_path)},
            "groundex": {r["id"]: r.get("text") or "" for r in jsonl(gx_path)},
        }
        sec = {it["id"] for it in items if "Form 4" in (it.get("kind") or "")}
        res: dict[str, Any] = {"sec_form_4_documents": sorted(sec)}
        for m in reps:
            no_sec = [0, 0]
            no_cap = [0, 0]
            reasons: dict[str, int] = {}
            quotes: dict[str, Any] = {
                "answered_with_a_quote": 0,
                "in_document": 0,
                "over_cap": 0,
                "over_cap_in_document": 0,
            }
            for it in items:
                ag = agreed_fields(
                    it,
                    label_values(it, labs["gemini"][it["id"]].get("text")),
                    label_values(it, labs["nemotron"][it["id"]].get("text")),
                )
                rows = field_verdicts(it, reps[m][it["id"]], ag)
                if it["id"] not in sec:
                    no_sec[0] += sum(r["full"] for r in rows)
                    no_sec[1] += len(rows)
                checked = check(it["document"], it["fields"], reps[m][it["id"]])["fields"]
                by_name = {f["name"]: f for f in checked}
                for f in checked:
                    if f["status"] == "review":
                        reasons[f["reason"]] = reasons.get(f["reason"], 0) + 1
                    if f["status"] != "null" and isinstance(f["evidence"], str) and f["evidence"].strip():
                        in_doc = f["span"] is not None  # the quote occurs in the document, whitespace aside
                        quotes["answered_with_a_quote"] += 1
                        quotes["in_document"] += in_doc
                        if f["reason"] == OVER_CAP:
                            quotes["over_cap"] += 1
                            quotes["over_cap_in_document"] += in_doc
                obj = parse_reply(reps[m][it["id"]])
                for f in it["fields"]:
                    if f["name"] not in ag:
                        continue
                    no_cap[1] += 1
                    if obj is None:
                        continue
                    v, _ = read_prediction(obj, f["name"])
                    gold = ag[f["name"]]
                    if gold is None:
                        no_cap[0] += v is None
                        continue
                    row = by_name[f["name"]]
                    passes = row["status"] == "accepted" or (
                        row["reason"] == OVER_CAP and row["span"] is not None and row["value_in_quote"]
                    )
                    no_cap[0] += bool(v is not None and value_matches(f["type"], v, gold) and passes)
            quotes["not_in_document"] = quotes["answered_with_a_quote"] - quotes["in_document"]
            n_q = quotes["answered_with_a_quote"]
            quotes["in_document_share"] = round(quotes["in_document"] / n_q, 4) if n_q else None
            res[m] = {
                "without_sec_form_4": [no_sec[0], no_sec[1], round(no_sec[0] / no_sec[1], 4) if no_sec[1] else None],
                "quote_cap_lifted": [no_cap[0], no_cap[1], round(no_cap[0] / no_cap[1], 4) if no_cap[1] else None],
                "review_reasons": reasons,
                "quotes": quotes,
            }
        out[name] = res
    return out


def cmd_report(args: argparse.Namespace) -> int:
    result: dict[str, Any] = {
        "what": "labels from two model families (Gemini 3.1 Pro through OpenRouter, Nemotron-3-Ultra on Nebius Token "
        "Factory) for the 41 judged public documents, and both models' saved replies scored on the fields the "
        "labellers agree on (20261211-extra-labels); value plus the registered quote check, no anchor requirement",
        "sets": {},
    }
    pooled: dict[str, dict[str, list[dict[str, Any]]]] = {}
    pooled_docs: list[str] = []
    cost = {"gemini": 0.0, "nemotron": 0.0}
    for name, (items_path, base_path, gx_path) in SETS.items():
        items = load_items(items_path)
        labs = {lab: {r["id"]: r for r in jsonl(RUN / f"{lab}-{name}.jsonl")} for lab in LABELLERS}
        for lab in LABELLERS:
            cost[lab] += usage_cost(list(labs[lab].values()), lab)
        reps = {
            "base": {r["id"]: r.get("text") or "" for r in jsonl(base_path)},
            "groundex": {r["id"]: r.get("text") or "" for r in jsonl(gx_path)},
        }
        per_doc: dict[str, dict[str, list[dict[str, Any]]]] = {}
        agreed_n = contested = no_answer = 0
        for it in items:
            a = label_values(it, labs["gemini"].get(it["id"], {}).get("text"))
            b = label_values(it, labs["nemotron"].get(it["id"], {}).get("text"))
            if a is None or b is None:
                no_answer += 1
            ag = agreed_fields(it, a, b)
            agreed_n += len(ag)
            contested += len(it["fields"]) - len(ag)
            per_doc[it["id"]] = {m: field_verdicts(it, reps[m].get(it["id"], ""), ag) for m in ("base", "groundex")}
        docs = [it["id"] for it in items if per_doc[it["id"]]["base"]]
        result["sets"][name] = {
            "fields": sum(len(it["fields"]) for it in items),
            "agreed_fields": agreed_n,
            "contested_fields": contested,
            "documents_without_both_labels": no_answer,
            **summary(per_doc, docs),
        }
        for d in docs:
            pooled[f"{name}:{d}"] = per_doc[d]
            pooled_docs.append(f"{name}:{d}")
    result["pooled_41"] = summary(pooled, pooled_docs)
    # calibration: Gemini (the label audit's replies) and Nemotron on the 22 labelled documents
    items22 = jsonl(Path(args.real_items))  # labels only: pointer documents are fine here
    gem22 = {r["id"]: r.get("text") for r in jsonl(GEMINI_REAL22)}
    nem22 = {r["id"]: r for r in jsonl(RUN / "nemotron-real22.jsonl")}
    cost["nemotron"] += usage_cost(list(nem22.values()), "nemotron")
    agree = match = 0
    for it in items22:
        ag = agreed_fields(
            it, label_values(it, gem22.get(it["id"])), label_values(it, nem22.get(it["id"], {}).get("text"))
        )
        for f in it["fields"]:
            if f["name"] not in ag:
                continue
            agree += 1
            gold = it["gold"][f["name"]]
            mine = ag[f["name"]]
            if (gold is None and mine is None) or (
                gold is not None and mine is not None and value_matches(f["type"], mine, gold["value"])
            ):
                match += 1
    result["calibration_real22"] = {
        "fields": sum(len(it["fields"]) for it in items22),
        "agreed_fields": agree,
        "agreed_fields_matching_our_labels": match,
        "share": round(match / agree, 4) if agree else None,
    }
    result["posthoc"] = posthoc()
    result["cost_usd"] = {k: round(v, 4) for k, v in cost.items()}
    Path(args.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({k: result["sets"][k] for k in result["sets"]}, indent=1)[:3000])
    print(json.dumps(result["pooled_41"], indent=1), json.dumps(result["calibration_real22"]), result["cost_usd"])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    lab = sub.add_parser("label")
    lab.add_argument("--labeller", choices=sorted(LABELLERS), required=True)
    lab.add_argument("--items", required=True)
    lab.add_argument("--out", required=True)
    lab.add_argument("--env-file", default="")
    lab.add_argument("--workers", type=int, default=4)
    rep = sub.add_parser("report")
    rep.add_argument("--out", required=True)
    rep.add_argument("--real-items", default=str(REAL22), help="the 22 with labels (the dataset's real/items.jsonl)")
    args = ap.parse_args()
    return cmd_label(args) if args.cmd == "label" else cmd_report(args)


if __name__ == "__main__":
    raise SystemExit(main())
