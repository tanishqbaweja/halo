"""20261211-business-docs: public business documents labelled where two model families agree (results/EXPERIMENTS.md).

    python scripts/business_docs.py report --items <items.jsonl> --base <replies> --groundex <replies> \
        --run results/runs/20261211-business-docs --out results/business_docs.json

The labels come from `scripts/extra_labels.py label` (gemini-business30.jsonl and nemotron-business30.jsonl in the run
folder), and the scoring is extra_labels.py's, unchanged: the fields both labellers agree on, a field fully right when
its value matches and its quote passes the registered quote check (null for an unstated field), every field of a reply
that does not parse counted wrong, and the paired bootstrap over documents (10,000 resamples, seed 7). Also reported:
the 30 pooled with the 41 documents of 20261211-extra-labels, scored the same way from their saved labels.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "scripts"))

import extra_labels as X  # noqa: E402  (scripts/extra_labels.py: the labelling rules and the scorer)


def per_document(
    items: list[dict[str, Any]], replies: dict[str, dict[str, str]], gem: dict[str, Any], nem: dict[str, Any]
) -> tuple[dict[str, dict[str, list[dict[str, Any]]]], dict[str, int]]:
    per: dict[str, dict[str, list[dict[str, Any]]]] = {}
    counts = {"fields": 0, "agreed_fields": 0, "documents_without_both_labels": 0}
    for it in items:
        a = X.label_values(it, gem.get(it["id"], {}).get("text"))
        b = X.label_values(it, nem.get(it["id"], {}).get("text"))
        if a is None or b is None:
            counts["documents_without_both_labels"] += 1
        ag = X.agreed_fields(it, a, b)
        counts["fields"] += len(it["fields"])
        counts["agreed_fields"] += len(ag)
        per[it["id"]] = {m: X.field_verdicts(it, replies[m].get(it["id"], ""), ag) for m in ("base", "groundex")}
    return per, counts


def cmd_report(args: argparse.Namespace) -> int:
    run = Path(args.run)
    items = X.jsonl(Path(args.items))
    replies = {
        "base": {r["id"]: r.get("text") or "" for r in X.jsonl(Path(args.base))},
        "groundex": {r["id"]: r.get("text") or "" for r in X.jsonl(Path(args.groundex))},
    }
    labs = {lab: {r["id"]: r for r in X.jsonl(run / f"{lab}-business30.jsonl")} for lab in X.LABELLERS}
    per, counts = per_document(items, replies, labs["gemini"], labs["nemotron"])
    docs = [it["id"] for it in items if per[it["id"]]["base"]]
    result: dict[str, Any] = {
        "what": "public business documents (20261211-business-docs), labelled where Gemini 3.1 Pro (OpenRouter) and "
        "Nemotron-3-Ultra (Token Factory) agree; both models' replies scored on the agreed fields as in "
        "20261211-extra-labels",
        "set": {**counts, **X.summary(per, docs)},
        "cost_usd": {lab: round(X.usage_cost(list(labs[lab].values()), lab), 4) for lab in X.LABELLERS},
    }
    # pooled with the 41 of 20261211-extra-labels, from their saved labels and replies
    pooled = {f"business30:{d}": per[d] for d in docs}
    for name, (items_path, base_path, gx_path) in X.SETS.items():
        its = X.load_items(items_path)
        reps = {
            "base": {r["id"]: r.get("text") or "" for r in X.jsonl(base_path)},
            "groundex": {r["id"]: r.get("text") or "" for r in X.jsonl(gx_path)},
        }
        lb = {lab: {r["id"]: r for r in X.jsonl(X.RUN / f"{lab}-{name}.jsonl")} for lab in X.LABELLERS}
        p41, _ = per_document(its, reps, lb["gemini"], lb["nemotron"])
        for d, v in p41.items():
            if v["base"]:
                pooled[f"{name}:{d}"] = v
    result["pooled_with_the_41"] = X.summary(pooled, list(pooled))
    Path(args.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("set", "pooled_with_the_41", "cost_usd")}, indent=1)[:2500])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--items", required=True)
    r.add_argument("--base", required=True)
    r.add_argument("--groundex", required=True)
    r.add_argument("--run", required=True)
    r.add_argument("--out", required=True)
    args = ap.parse_args()
    return cmd_report(args)


if __name__ == "__main__":
    raise SystemExit(main())
