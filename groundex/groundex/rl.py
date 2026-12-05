"""Offline GRPO rows from sampled completions, rewarded by the deterministic scorer.

    python -m groundex.rl --items train.jsonl --samples samples.jsonl --out grpo.jsonl

`samples.jsonl` holds {"id", "completions": [text, ...]} per item (k completions sampled from the SFT model). The
reward of a completion is its strict field F1 on that item, so a reply earns credit only for values that are right and
quoted from the place the document states them, and loses it for every invented value. Groups whose completions all
score the same carry no advantage and are dropped. Output rows have Halo's offline GRPO shape: prompt, completions,
rewards (one group per row).
"""

from __future__ import annotations

import argparse
import json
from typing import Any

from .prompt import messages
from .score import score_item


def item_f1(result: dict[str, Any]) -> float:
    c = {"tp": 0, "fp": 0, "fn": 0}
    for f in result["fields"]:
        o = f["outcome"]
        if o == "correct":
            c["tp"] += 1
        elif o == "hallucinated":
            c["fp"] += 1
        elif o == "missed":
            c["fn"] += 1
        elif o in ("wrong_value", "bad_evidence"):
            c["fp"] += 1
            c["fn"] += 1
    denom = 2 * c["tp"] + c["fp"] + c["fn"]
    return 2 * c["tp"] / denom if denom else 1.0


def reward(item: dict[str, Any], completion: str) -> float:
    """Strict F1 of the reply on this item; 0 when the reply is not one JSON object with exactly the asked keys."""
    r = score_item(item, completion)
    if not r["keys_ok"]:
        return 0.0
    return round(item_f1(r), 4)


def build_rows(
    items: dict[str, dict[str, Any]], samples: list[dict[str, Any]], min_spread: float = 1e-6
) -> tuple[list, dict]:
    rows, stats = [], {"groups": 0, "dropped_flat": 0, "completions": 0}
    for s in samples:
        it = items[s["id"]]
        comps = [c for c in s["completions"] if c is not None]
        if len(comps) < 2:
            continue
        rewards = [reward(it, c) for c in comps]
        stats["groups"] += 1
        if max(rewards) - min(rewards) <= min_spread:
            stats["dropped_flat"] += 1
            continue
        stats["completions"] += len(comps)
        rows.append(
            {
                "id": it["id"],
                "prompt": messages(it),
                "completions": [[{"role": "assistant", "content": c}] for c in comps],
                "rewards": rewards,
            }
        )
    stats["rows"] = len(rows)
    return rows, stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True, nargs="+")
    ap.add_argument("--samples", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    items: dict[str, dict[str, Any]] = {}
    for p in args.items:
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    it = json.loads(line)
                    items[it["id"]] = it
    if any(it["split"] != "train" for it in items.values()):
        raise SystemExit("refusing to build RL rows from eval items")
    with open(args.samples, encoding="utf-8") as fh:
        samples = [json.loads(x) for x in fh if x.strip()]
    rows, stats = build_rows(items, samples)
    with open(args.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps(stats))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
