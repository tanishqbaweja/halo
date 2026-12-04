"""Offline GRPO rows from sampled replies, under each experiment arm's reward.

    # rows to price with White Circle (no rewards yet; every group with two or more finished replies)
    python -m groundex.grpo_rows --items items.jsonl --samples samples.jsonl --arm raw --out raw.jsonl
    # training rows
    python -m groundex.grpo_rows --items items.jsonl --samples samples.jsonl --arm gold --out gold.jsonl
    python -m groundex.grpo_rows --items items.jsonl --samples samples.jsonl --arm citation --out citation.jsonl
    python -m groundex.grpo_rows --items items.jsonl --samples samples.jsonl --arm citation_wc \
        --wc-scored raw-scored.jsonl --wc-weight 1.0 --out citation_wc.jsonl

Arms: `gold` = strict field F1 against the labels; `citation` = what code can check without labels
(`rewards.citation`); `citation_wc` = citation + weight x White Circle score (the share of the grounding policies that
did not flag the reply, from Halo's score-offline-grpo over the raw rows; a reply White Circle left unscored is
dropped). Training rows keep only Halo's columns (prompt, completions, rewards), one group per row, and drop groups
whose replies all earn the same reward (no advantage to learn from).
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from typing import Any

from .prompt import messages
from .rewards import citation, gold_f1


def _load(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _key(row_id: str, text: str) -> tuple[str, str]:
    return row_id, text


def wc_scores(path: str) -> dict[tuple[str, str], float]:
    """(row id, reply text) -> White Circle score, from Halo's scored raw rows."""
    out = {}
    for row in _load(path):
        for comp, r in zip(row["completions"], row["rewards"], strict=True):
            out[_key(row["id"], comp[0]["content"])] = float(r)
    return out


def build(items: dict[str, dict[str, Any]], samples: list[dict[str, Any]], arm: str,
          wc: dict[tuple[str, str], float] | None = None, wc_weight: float = 1.0,
          raw_citation_spread_only: bool = True) -> tuple[list, dict]:
    stats: Counter = Counter()
    rows = []
    for s in samples:
        item = items[s["id"]]
        if item["split"] != "train":
            raise SystemExit(f"refusing to build training rows from {item['split']} item {item['id']}")
        texts = [t for t in s["completions"] if t is not None]
        stats["groups_in"] += 1
        stats["truncated"] += sum(t is None for t in s["completions"])
        if len(texts) < 2:
            stats["groups_too_small"] += 1
            continue
        if arm == "raw":
            # Rows for White Circle: each distinct reply once (its verdict is reused for every copy, a cached call),
            # and only groups where the label-free citation reward differs, the groups the citation arms train on.
            if raw_citation_spread_only:
                cits = [citation(item, t) for t in texts]
                if max(cits) - min(cits) <= 1e-9:
                    stats["groups_flat_citation"] += 1
                    continue
            unique = list(dict.fromkeys(texts))
            stats["duplicates_skipped"] += len(texts) - len(unique)
            rows.append({"id": item["id"], "prompt": messages(item),
                         "completions": [[{"role": "assistant", "content": t}] for t in unique]})
            stats["completions"] += len(unique)
            continue
        kept, rewards = [], []
        for t in texts:
            if arm == "gold":
                r = gold_f1(item, t)
            elif arm == "citation":
                r = citation(item, t)
            elif arm == "citation_wc":
                w = (wc or {}).get(_key(item["id"], t))
                if w is None:
                    stats["wc_unscored"] += 1
                    continue
                r = citation(item, t) + wc_weight * w
            else:
                raise ValueError(arm)
            kept.append(t)
            rewards.append(round(r, 6))
        if len(kept) < 2 or max(rewards) - min(rewards) <= 1e-9:
            stats["groups_flat"] += 1
            continue
        rows.append({"prompt": messages(item), "completions": [[{"role": "assistant", "content": t}] for t in kept],
                     "rewards": rewards})
        stats["completions"] += len(kept)
    stats["rows"] = len(rows)
    return rows, dict(stats)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--samples", required=True)
    ap.add_argument("--arm", required=True, choices=["raw", "gold", "citation", "citation_wc"])
    ap.add_argument("--wc-scored", default="")
    ap.add_argument("--wc-weight", type=float, default=1.0)
    ap.add_argument("--raw-all-groups", action="store_true",
                    help="raw rows for every group, not only those where the citation reward differs")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    items = {it["id"]: it for it in _load(args.items)}
    if args.arm == "citation_wc" and not args.wc_scored:
        raise SystemExit("--arm citation_wc needs --wc-scored")
    wc = wc_scores(args.wc_scored) if args.arm == "citation_wc" else None
    rows, stats = build(items, _load(args.samples), args.arm, wc, args.wc_weight,
                        raw_citation_spread_only=not args.raw_all_groups)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    print(json.dumps(stats, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
