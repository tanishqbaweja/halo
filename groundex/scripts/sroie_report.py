"""Score saved replies on the SROIE items (scripts/build_sroie.py) and write results/sroie.json.

    python scripts/sroie_report.py --items <sroie.jsonl> --run base=<replies.jsonl> --run groundex=<replies.jsonl> \
        --out results/sroie.json

The scorer is groundex.score, as for every set; the summaries, the paired document bootstrap (10,000 resamples, numpy
seed 7) and the exact McNemar tests come from groundex.secondary. Primary metrics (pre-registered in EXPERIMENTS.md,
20261208-sroie): value F1 and the share of receipts with every value right, since only the values are the SROIE
organisers' labels; strict F1 and document exact also depend on the evidence anchors build_sroie.py computes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.score import parse_reply, score_item  # noqa: E402
from groundex.secondary import compare, load_rows, score_run, summarise  # noqa: E402


def per_field(items: dict[str, dict], path: str, ids: list[str]) -> dict[str, dict[str, float]]:
    replies = {r["id"]: r.get("text") or "" for r in load_rows(path)}
    acc: dict[str, list[int]] = {}
    for i in ids:
        for f in score_item(items[i], replies[i])["fields"]:
            a = acc.setdefault(f["name"], [0, 0, 0])
            a[0] += 1
            a[1] += int(f["value_ok"])
            a[2] += int(f["strict_ok"])
    return {
        k: {"fields": n, "value_right": round(v / n, 4), "strict_right": round(s / n, 4)}
        for k, (n, v, s) in acc.items()
    }


def json_ok(path: str, ids: list[str]) -> float:
    replies = {r["id"]: r.get("text") or "" for r in load_rows(path)}
    return round(sum(parse_reply(replies[i]) is not None for i in ids) / len(ids), 4)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--run", action="append", required=True, help="name=replies.jsonl (repeatable; first is the base)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = load_rows(args.items)
    items = {r["id"]: r for r in rows}
    ids = [r["id"] for r in rows]
    runs = dict(x.split("=", 1) for x in args.run)
    scored = {name: score_run(items, path, ids) for name, path in runs.items()}
    names = list(runs)
    out = {
        "what": "SROIE (ICDAR 2019 scanned receipts; labels by the competition's organisers), 712 receipt images (626 distinct receipts and 86 duplicate copies) of the "
        "Hugging Face mirror Voxel51/scanned_receipts, built by groundex/scripts/build_sroie.py",
        "items": {
            "receipts": len(ids),
            "fields": sum(len(r["fields"]) for r in rows),
            "fields_without_anchor": sum(1 for r in rows for g in r["gold"].values() if not g["anchors"]),
            "sha256": hashlib.sha256(Path(args.items).read_bytes()).hexdigest(),
        },
        "primary": ["value_f1", "value_doc_exact"],
        "models": {
            n: summarise(scored[n]) | {"json_ok": json_ok(runs[n], ids), "per_field": per_field(items, runs[n], ids)}
            for n in names
        },
        "differences": compare(scored, [(n, names[0]) for n in names[1:]], np.random.default_rng(7)),
        "replies": {n: Path(p).name for n, p in runs.items()},
    }
    # the markup-tolerant rule of groundex.secondary is not part of this check (the receipts carry no markup, and the
    # registration names strict and value metrics only), so its columns are left out; answers for absent fields stay
    # (registered, though no field is absent here, so they are 0 by construction)
    for m in out["models"].values():
        for k in ("tolerant_f1", "tolerant_doc_exact"):
            m.pop(k, None)
    for d in out["differences"].values():
        for k in ("tolerant_f1", "tolerant_doc_exact", "mcnemar_tolerant_doc_exact"):
            d.pop(k, None)
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    for n in names:
        m = out["models"][n]
        print(n, {k: m[k] for k in ("value_f1", "value_doc_exact", "strict_f1", "strict_doc_exact", "json_ok")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
