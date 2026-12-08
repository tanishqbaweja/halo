"""Score NuExtract 2.0 8B's replies (modal_jobs/eval_nuextract.py) against groundex and the base model on the same items,
on value-level metrics only (NuExtract gives no evidence), and write results/nuextract.json.

    python scripts/nuextract_report.py --set sroie=<items>,<nuextract replies>,<groundex replies>,<base replies> \
        --set real=... --set seed4=... --out results/nuextract.json

The scorer is groundex.score; the summaries, the paired document bootstrap (10,000 resamples, numpy seed 7) and the
exact McNemar tests come from groundex.secondary. Pre-registered in EXPERIMENTS.md, 20261208-nuextract.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.score import parse_reply  # noqa: E402
from groundex.secondary import compare, load_rows, score_run, summarise  # noqa: E402

KEEP = ("value_f1", "value_doc_exact", "hallucination", "documents")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", action="append", required=True, help="name=items,nuextract,groundex,base")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out: dict = {
        "what": "NuExtract 2.0 8B (numind/NuExtract-2.0-8B, revision a470f0b5, MIT), an open extraction model that "
        "returns values without evidence, against groundex and the base model on the same items; value-level metrics",
        "sets": {},
    }
    rng = np.random.default_rng(7)
    for spec in args.set:
        name, paths = spec.split("=", 1)
        items_path, *runs = paths.split(",")
        rows = load_rows(items_path)
        items = {r["id"]: r for r in rows}
        ids = [r["id"] for r in rows]
        named = dict(zip(("nuextract", "groundex", "base"), runs, strict=True))
        scored = {n: score_run(items, p, ids) for n, p in named.items()}
        models = {}
        for n, p in named.items():
            replies = {r["id"]: r.get("text") or "" for r in load_rows(p)}
            s = summarise(scored[n])
            models[n] = {k: s[k] for k in KEEP} | {
                "json_ok": round(sum(parse_reply(replies[i]) is not None for i in ids) / len(ids), 4)
            }
        diffs = compare(scored, [("groundex", "nuextract"), ("nuextract", "base")], rng)
        out["sets"][name] = {
            "items_sha256": hashlib.sha256(Path(items_path).read_bytes()).hexdigest(),
            "models": models,
            "differences": {
                k: {m: v[m] for m in ("value_f1", "value_doc_exact", "mcnemar_value_doc_exact")}
                for k, v in diffs.items()
            },
            "replies": {n: Path(p).name for n, p in named.items()},
        }
        print(name, {n: {k: models[n][k] for k in ("value_f1", "value_doc_exact", "json_ok")} for n in models})
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
