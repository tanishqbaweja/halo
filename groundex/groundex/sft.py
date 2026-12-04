"""Build SFT rows for Halo: `python -m groundex.sft --items train.jsonl [--general general.jsonl] --out sft.jsonl`.

Each extraction item becomes {"id", "source", "messages": [system, user, assistant]} where the assistant turn is the
reference answer built from the gold record, so no model writes the labels. General rows (the base model's own answers
to general prompts) are mixed in at the share given by --general-share, to keep general skills where they were.
"""

from __future__ import annotations

import argparse
import json
import random
from typing import Any

from .prompt import gold_answer, messages


def extraction_row(item: dict[str, Any]) -> dict[str, Any]:
    msgs = messages(item) + [{"role": "assistant", "content": gold_answer(item)}]
    return {"id": item["id"], "source": f"groundex/{item['family']}/{item['skin']}", "messages": msgs}


def build(items: list[dict[str, Any]], general: list[dict[str, Any]], general_share: float, seed: int) -> list[dict]:
    rows = [extraction_row(it) for it in items]
    if general and general_share > 0:
        want = round(len(rows) * general_share / (1 - general_share))
        rng = random.Random(f"sft-mix|{seed}")
        picked = rng.sample(general, min(want, len(general)))
        rows += [{"id": g["id"], "source": g.get("source", "general"), "messages": g["messages"]} for g in picked]
    random.Random(f"sft-order|{seed}").shuffle(rows)
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True, nargs="+", help="item JSONL files (train split)")
    ap.add_argument("--general", default="", help="JSONL of general rows with a messages column")
    ap.add_argument("--general-share", type=float, default=0.15)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    items = []
    for path in args.items:
        with open(path, encoding="utf-8") as fh:
            items += [json.loads(line) for line in fh if line.strip()]
    if any(it["split"] != "train" for it in items):
        raise SystemExit("refusing to train on eval items")
    general = []
    if args.general:
        with open(args.general, encoding="utf-8") as fh:
            general = [json.loads(line) for line in fh if line.strip()]
    rows = build(items, general, args.general_share, args.seed)
    with open(args.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} rows -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
