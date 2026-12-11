"""groundex first, an API model only for what the quote check flags (results/EXPERIMENTS.md, 20261211-cascade).

    python scripts/cascade.py --real-items <the 22 items.jsonl> --out results/cascade.json

Saved replies only, no calls. groundex answers every document; groundex.quote_check.check decides, without labels,
which documents go out: a reply that does not parse, or one with an answered field sent to review. Field-level cascade
(primary): each field under review takes the API model's entry for that field; accepted and null fields keep
groundex's; a groundex reply that does not parse is replaced whole; an API reply that does not parse leaves groundex's
reply as it is. Document-level cascade (secondary): an escalated document takes the API reply whole (or keeps
groundex's when the API reply does not parse). Everything is scored with the registered scorer (groundex.score).
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from groundex.generate import generate  # noqa: E402
from groundex.quote_check import check  # noqa: E402
from groundex.score import aggregate, parse_reply, score_item  # noqa: E402

RUNS = HERE / "results" / "runs" / "20261210-api-references"
GROUNDEX = {  # the released model's H100 evaluation replies
    "seed4": HERE / "results/runs/20261205-eval-fresh-s4/sftv3/replies-55533f0b2453.jsonl",
    "real22": HERE / "results/runs/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl",
}
API_FILE = {"seed4": "seed4.jsonl.gz", "real22": "real.jsonl"}
PRIMARY = "deepseek_deepseek-v4.1-flash"
EVAL_ONLY_FAMILIES = {"insurance_claim", "utility_bill"}  # never in training (groundex.secondary)
METRICS = ("doc_exact_rate", "strict_f1", "value_f1")


def jsonl(path: Path) -> list[dict[str, Any]]:
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def route(item: dict[str, Any], g_text: str) -> tuple[bool, list[str] | None]:
    """(escalated, the fields under review; None when groundex's reply does not parse)."""
    res = check(item["document"], item["fields"], g_text)
    if not res["parsed"]:
        return True, None
    review = [f["name"] for f in res["fields"] if f["status"] == "review"]
    return bool(review), review


def field_level(item: dict[str, Any], g_text: str, a_text: str, review: list[str] | None) -> tuple[str, int]:
    """(the merged reply, fields taken from the API)."""
    a = parse_reply(a_text)
    if a is None:
        return g_text, 0
    if review is None:
        return a_text, len(item["fields"])
    g = parse_reply(g_text) or {}
    merged = {f["name"]: (a.get(f["name"]) if f["name"] in review else g.get(f["name"])) for f in item["fields"]}
    return json.dumps(merged, ensure_ascii=False), len(review)


def metrics(items: list[dict[str, Any]], replies: dict[str, str]) -> tuple[dict[str, Any], dict[str, bool]]:
    scored = [score_item(it, replies[it["id"]]) for it in items]
    agg = aggregate(scored)
    out: dict[str, Any] = {k: agg[k] for k in METRICS}
    out["documents_exact"] = sum(r["exact"] for r in scored)
    ev = [r for r in scored if r["family"] in EVAL_ONLY_FAMILIES]
    if ev:
        out["eval_only_families_exact"] = [sum(r["exact"] for r in ev), len(ev)]
    return out, {r["id"]: r["exact"] for r in scored}


def paired(a: dict[str, bool], b: dict[str, bool], ids: list[str]) -> dict[str, Any]:
    """Document-exact difference a - b with a paired bootstrap interval over documents (10,000 resamples, seed 7)."""
    rng = random.Random(7)
    d = [int(a[i]) - int(b[i]) for i in ids]
    n = len(d)
    boots = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(10_000))
    return {"difference": round(sum(d) / n, 4), "ci95": [round(boots[249], 4), round(boots[9749], 4)]}


def run_set(name: str, items: list[dict[str, Any]], l4_cost: float) -> dict[str, Any]:
    g = {r["id"]: r.get("text") or "" for r in jsonl(GROUNDEX[name])}
    ids = [it["id"] for it in items]
    routes = {it["id"]: route(it, g[it["id"]]) for it in items}
    escalated = [i for i in ids if routes[i][0]]
    n_review = sum(len(r[1]) for r in routes.values() if r[1])
    g_m, g_ok = metrics(items, g)
    out: dict[str, Any] = {
        "documents": len(items),
        "escalated_documents": [len(escalated), len(items), round(len(escalated) / len(items), 4)],
        "groundex_replies_not_parsing": sum(1 for r in routes.values() if r[1] is None),
        "fields_under_review": n_review,
        "groundex_alone": g_m,
        "groundex_l4_cost_per_document_usd": l4_cost,
        "models": {},
    }
    for d in sorted(p for p in RUNS.iterdir() if (p / API_FILE[name]).exists()):
        rows = {r["id"]: r for r in jsonl(d / API_FILE[name])}
        a = {i: (rows.get(i) or {}).get("text") or "" for i in ids}
        cost = {i: float((rows.get(i) or {}).get("cost_usd") or 0.0) for i in ids}
        fl, from_api = {}, 0
        for it in items:
            fl[it["id"]], k = field_level(it, g[it["id"]], a[it["id"]], routes[it["id"]][1])
            from_api += k if routes[it["id"]][0] else 0
        dl = {i: (a[i] if routes[i][0] and parse_reply(a[i]) is not None else g[i]) for i in ids}
        a_m, a_ok = metrics(items, a)
        f_m, f_ok = metrics(items, fl)
        d_m, d_ok = metrics(items, dl)
        api_cost_escalated = sum(cost[i] for i in escalated) / len(ids)
        out["models"][d.name] = {
            "api_alone": {**a_m, "cost_per_document_usd": round(sum(cost.values()) / len(ids), 7)},
            "field_level": {
                **f_m,
                "fields_from_api": from_api,
                "api_cost_per_document_usd": round(api_cost_escalated, 7),
            },
            "document_level": {**d_m, "api_cost_per_document_usd": round(api_cost_escalated, 7)},
            "field_level_minus_api_alone": paired(f_ok, a_ok, ids),
            "field_level_minus_groundex_alone": paired(f_ok, g_ok, ids),
            "document_level_minus_api_alone": paired(d_ok, a_ok, ids),
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--real-items", required=True, help="the 22 labelled specimen forms (items with gold)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    l4 = json.loads((HERE / "results/api_references.json").read_text(encoding="utf-8"))["groundex_on_one_l4"]
    sets = {
        "seed4": (generate("eval", 4, 500), l4["seed4"]["cost_per_document_usd"]),
        "real22": (jsonl(Path(args.real_items)), l4["real"]["cost_per_document_usd"]),
    }
    result: dict[str, Any] = {
        "what": "groundex answers every document; only documents the label-free quote check flags go to an API model "
        "(saved replies from 20261210-api-references, no new calls); registered as 20261211-cascade",
        "primary_model": PRIMARY,
        "sets": {name: run_set(name, items, cost) for name, (items, cost) in sets.items()},
    }
    Path(args.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    for name, s in result["sets"].items():
        p = s["models"].get(PRIMARY, {})
        print(
            name,
            s["escalated_documents"],
            s["groundex_alone"]["doc_exact_rate"],
            {k: p.get(k, {}).get("doc_exact_rate") for k in ("api_alone", "field_level", "document_level")},
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
