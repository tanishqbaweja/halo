"""The White Circle study's full table: every arm and training seed on the three sets, with the costs beside the
hallucination numbers (valid replies, missed stated fields, document exact), all recomputed from the saved replies with
groundex.report's definitions.

    python scripts/wc_full_table.py --eval-items <dataset>/eval/eval-s1.jsonl --probe-items <dataset>/eval/probe-s900-s901.jsonl \
        --real-items <the 22 real items> --out results/white_circle_table.json

Replies are read from results/runs/ (paths in ARMS). hallucination = answered absent fields / absent fields on valid
replies (one JSON object with exactly the requested keys); missed = stated fields left null on valid replies.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from groundex.report import _load, summarise  # noqa: E402

R = "results/runs/"
ARMS = {
    "start (SFT v2)": {
        "eval": R + "20261204-eval-sft-v2/replies.jsonl",
        "probe": R + "20261204-eval-probe-sft-v2/replies.jsonl.gz",
        "real": R + "20261205-eval-real/replies-sft-v2.jsonl",
    },
    "A citation, seed 42": {
        "eval": R + "20261205-eval-ab-r1k/a/replies.jsonl",
        "probe": R + "20261205-eval-ab-r1k/a/replies-probe-s900-s901-n4000.jsonl.gz",
        "real": R + "20261205-eval-ab-r1k/a/replies-real-v2.jsonl",
    },
    "A citation, seed 7": {
        "eval": R + "20261205-eval-a7/replies.jsonl",
        "probe": R + "20261205-eval-a7/replies-probe-s900-s901-n4000.jsonl.gz",
        "real": R + "20261205-eval-a7/replies-real-v2.jsonl",
    },
    "B3 citation + White Circle, seed 42": {
        "eval": R + "20261205-eval-b3-sftv3/b3/replies.jsonl",
        "probe": R + "20261205-eval-b3-sftv3/b3/replies-probe-s900-s901-n4000.jsonl.gz",
        "real": R + "20261205-eval-b3-sftv3/b3/replies-real-v2.jsonl",
    },
    "B3 citation + White Circle, seed 7": {
        "eval": R + "20261205-eval-b3s7/replies.jsonl",
        "probe": R + "20261205-eval-b3s7/replies-probe-s900-s901-n4000.jsonl.gz",
        "real": R + "20261205-eval-b3s7/replies-real-v2.jsonl",
    },
    # the code-only control (2026-12-07): the B3 rows and recipe, with no White Circle verdict on the penalty
    "CC citation + code-only penalty, seed 42": {
        "eval": R + "20261207-wc-control/eval-s42/eval/replies-9a6dba91e054.jsonl.gz",
        "probe": R + "20261207-wc-control/eval-s42/probe/replies-9a6dba91e054.jsonl.gz",
        "real": R + "20261207-wc-control/eval-s42/real/replies-9a6dba91e054.jsonl.gz",
    },
    "CC citation + code-only penalty, seed 7": {
        "eval": R + "20261207-wc-control/eval-s7/eval/replies-1c6bab4ecfd7.jsonl.gz",
        "probe": R + "20261207-wc-control/eval-s7/probe/replies-1c6bab4ecfd7.jsonl.gz",
        "real": R + "20261207-wc-control/eval-s7/real/replies-1c6bab4ecfd7.jsonl.gz",
    },
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--eval-items", required=True)
    ap.add_argument("--probe-items", required=True)
    ap.add_argument("--real-items", required=True)
    ap.add_argument(
        "--extra", nargs="*", default=[], help="name:set=replies for more arms (e.g. the code-only control)"
    )
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    items = {
        name: {r["id"]: r for r in _load(p)}
        for name, p in (("eval", args.eval_items), ("probe", args.probe_items), ("real", args.real_items))
    }
    arms = {k: dict(v) for k, v in ARMS.items()}
    for spec in args.extra:
        name_set, path = spec.split("=", 1)
        name, which = name_set.rsplit(":", 1)
        arms.setdefault(name, {})[which] = path
    table: dict = {}
    for arm, paths in arms.items():
        table[arm] = {}
        for which, path in paths.items():
            s = summarise(items[which], _load(path))
            table[arm][which] = {
                k: s[k] for k in ("replies", "valid", "doc_exact", "halluc_valid", "fills", "absent", "missed")
            }
            table[arm][which]["source"] = path
    out = {
        "what": "White Circle study, every arm and seed (offline GRPO on SFT v2; identical rows and recipe; only the reward "
        "differs; arm CC, the code-only control, added 2026-12-07)",
        "definitions": "valid = one JSON object with exactly the requested keys; halluc_valid = fills / absent on valid "
        "replies; missed = stated fields left null on valid replies; doc_exact over all replies",
        "first_computed": "2026-12-07",
        "table": table,
    }
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    for arm, sets in table.items():
        cells = " | ".join(
            f"{w}: valid {v['valid']}, halluc {v['halluc_valid']}, missed {v['missed']}, doc exact {v['doc_exact']}"
            for w, v in sets.items()
        )
        print(f"{arm} | {cells}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
