"""One table of a checkpoint's (or several checkpoints') results on item sets, from saved replies.

    python -m groundex.report --items eval.jsonl --runs sft-v2=replies.jsonl a=replies-a.jsonl [--split-family]

Per run: replies, valid share (one JSON object with exactly the requested keys), strict F1 and doc exact over all
replies (an invalid reply scores every field as unanswered), and over valid replies only: hallucination (absent fields
answered), misses, wrong values, bad evidence. The valid-only view keeps a broken reply from looking like restraint.
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter
from typing import Any

from .score import aggregate, score_item


def _load(path: str) -> list[dict[str, Any]]:
    """A JSONL file; a `.gz` one is read compressed (the repository keeps the 4,000-item replies that way)."""
    with gzip.open(path, "rt", encoding="utf-8") if str(path).endswith(".gz") else open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def summarise(items: dict[str, dict], replies: list[dict], keep=lambda it: True) -> dict[str, Any]:
    results, valid, counts = [], 0, Counter()
    for r in replies:
        it = items.get(r["id"])
        if it is None or not keep(it):
            continue
        res = score_item(it, r.get("text") or "")
        results.append(res)
        if res["keys_ok"]:
            valid += 1
            counts.update(f["outcome"] for f in res["fields"])
            counts["exact"] += res["exact"]
    agg = aggregate(results) if results else {}
    absent = counts["hallucinated"] + counts["correct_null"]
    return {
        "replies": len(results),
        "valid": round(valid / len(results), 4) if results else None,
        "strict_f1": agg.get("strict_f1"),
        "doc_exact": agg.get("doc_exact_rate"),
        "halluc_valid": round(counts["hallucinated"] / absent, 4) if absent else None,
        "fills": counts["hallucinated"],
        "absent": absent,
        "missed": counts["missed"],
        "wrong_value": counts["wrong_value"],
        "bad_evidence": counts["bad_evidence"],
        "doc_exact_valid": round(counts["exact"] / valid, 4) if valid else None,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--runs", nargs="+", required=True, help="name=replies.jsonl")
    ap.add_argument(
        "--split",
        default="",
        choices=["", "family", "profile"],
        help="also report by family, or by generator profile (standard / hard)",
    )
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    items = {it["id"]: it for it in _load(args.items)}
    table: dict[str, Any] = {}
    for spec in args.runs:
        name, path = spec.split("=", 1)
        replies = _load(path)
        table[name] = {"all": summarise(items, replies)}
        if args.split == "family":
            for fam in sorted({it["family"] for it in items.values()}):
                table[name][fam] = summarise(items, replies, lambda it, f=fam: it["family"] == f)
        elif args.split == "profile":
            table[name]["standard"] = summarise(items, replies, lambda it: "profile" not in it)
            table[name]["hard"] = summarise(items, replies, lambda it: it.get("profile") == "hard")
    if args.json:
        print(json.dumps(table, indent=1))
        return 0
    cols = [
        "replies",
        "valid",
        "strict_f1",
        "doc_exact",
        "halluc_valid",
        "fills",
        "absent",
        "missed",
        "wrong_value",
        "bad_evidence",
        "doc_exact_valid",
    ]
    print(f"{'run / subset':28s} " + " ".join(f"{c:>11s}" for c in cols))
    for name, parts in table.items():
        for part, row in parts.items():
            label = name if part == "all" else f"  {part}"
            print(f"{label[:28]:28s} " + " ".join(f"{('-' if row.get(c) is None else row[c]):>11}" for c in cols))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
