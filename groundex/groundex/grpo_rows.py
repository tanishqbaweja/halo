"""Offline GRPO rows from sampled replies, under each experiment arm's reward.

    # rows for White Circle to price: each distinct reply once, only groups whose citation reward differs
    python -m groundex.grpo_rows raw --items items.jsonl --samples samples.jsonl --out raw.jsonl --fold-system
    # the main model's rows: gold strict F1
    python -m groundex.grpo_rows gold --items items.jsonl --samples samples.jsonl --out gold.jsonl --groups 200
    # the White Circle study's two arms, from identical groups and replies
    python -m groundex.grpo_rows pair --items items.jsonl --samples samples.jsonl --wc-scored raw-scored.jsonl \
        --wc-weight 1.0 --out-a citation.jsonl --out-b citation_wc.jsonl --groups 200

Arms: `gold` = strict field F1 against the labels; A = `citation` (rewards.citation: what code can check without
labels); B = citation + weight x White Circle score (the share of the grounding policies that did not flag the reply,
from Halo's score-offline-grpo over the raw rows). The pair keeps exactly the same groups and replies in A and B: a
reply White Circle left unscored leaves both, and a group flat under either reward leaves both, so the arms differ
only in the White Circle term. `--groups N` keeps N groups drawn with a fixed seed (one epoch = N x k / 16 steps
for every arm). Training rows hold only Halo's columns (prompt, completions, rewards), one group per row.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from typing import Any

from .prompt import messages
from .rewards import citation, gold_f1
from .score import parse_reply, read_prediction


def _load(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _write(path: str, rows: list[dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def _texts(sample: dict[str, Any]) -> list[str]:
    return [t for t in sample["completions"] if t is not None and t.strip()]


def _row(item: dict[str, Any], texts: list[str], rewards: list[float]) -> dict[str, Any]:
    return {
        "prompt": messages(item),
        "completions": [[{"role": "assistant", "content": t}] for t in texts],
        "rewards": [round(r, 6) for r in rewards],
    }


def _flat(rewards: list[float]) -> bool:
    return len(rewards) < 2 or max(rewards) - min(rewards) <= 1e-9


def _check_train(item: dict[str, Any]) -> None:
    if item["split"] != "train":
        raise SystemExit(f"refusing to build training rows from {item['split']} item {item['id']}")


def _subset(keys: list[str], n: int | None, seed: int) -> set[str]:
    if n is None or len(keys) <= n:
        return set(keys)
    return set(random.Random(seed).sample(sorted(keys), n))


def raw_rows(items: dict, samples: list, fold_system: bool = False, all_groups: bool = False) -> tuple[list, dict]:
    """Rows for White Circle: each distinct reply of a group once (its verdict serves every copy: a cached call),
    and by default only groups whose citation reward differs (the groups the citation arms can train on). With
    `fold_system` the system text opens the user turn, so a check is 2 events instead of 3 (the project limit counts
    events); the training rows keep the system turn."""
    stats: Counter = Counter()
    rows = []
    for s in samples:
        item = items[s["id"]]
        _check_train(item)
        texts = _texts(s)
        stats["groups_in"] += 1
        if len(texts) < 2:
            stats["groups_too_small"] += 1
            continue
        if not all_groups and _flat([citation(item, t) for t in texts]):
            stats["groups_flat_citation"] += 1
            continue
        unique = list(dict.fromkeys(texts))
        stats["duplicates_skipped"] += len(texts) - len(unique)
        prompt = messages(item)
        if fold_system:
            prompt = [{"role": "user", "content": prompt[0]["content"] + "\n\n" + prompt[1]["content"]}]
        rows.append(
            {
                "id": item["id"],
                "prompt": prompt,
                "completions": [[{"role": "assistant", "content": t}] for t in unique],
            }
        )
        stats["completions"] += len(unique)
    stats["rows"] = len(rows)
    return rows, dict(stats)


def wc_scores(path: str) -> tuple[dict[tuple[str, str], float], set[str]]:
    """(item id, reply text) -> White Circle score from Halo's scored raw rows, and the ids of the groups sent."""
    out, ids = {}, set()
    for row in _load(path):
        ids.add(row["id"])
        for comp, r in zip(row["completions"], row["rewards"], strict=True):
            r = float(r)
            if not 0.0 <= r <= 1.0:
                raise SystemExit(f"White Circle score {r} outside [0, 1] in {path}: score with --terms grounding=1")
            out[(row["id"], comp[0]["content"])] = r
    return out, ids


def gold_rows(items: dict, samples: list, groups: int | None, seed: int) -> tuple[list, dict]:
    stats: Counter = Counter()
    kept: dict[str, dict] = {}
    for s in samples:
        item = items[s["id"]]
        _check_train(item)
        texts = _texts(s)
        stats["groups_in"] += 1
        rewards = [gold_f1(item, t) for t in texts]
        if _flat(rewards):
            stats["groups_flat"] += 1
            continue
        kept[item["id"]] = _row(item, texts, rewards)
    chosen = _subset(list(kept), groups, seed)
    rows = [kept[k] for k in kept if k in chosen]
    stats.update(
        {"groups_nonflat": len(kept), "rows": len(rows), "completions": sum(len(r["completions"]) for r in rows)}
    )
    return rows, dict(stats)


def pair_rows(
    items: dict, samples: list, wc: dict, sent: set[str], wc_weight: float, groups: int | None, seed: int
) -> tuple[list, list, dict]:
    stats: Counter = Counter()
    kept: dict[str, tuple[dict, dict]] = {}
    for s in samples:
        item = items[s["id"]]
        _check_train(item)
        stats["groups_in"] += 1
        if item["id"] not in sent:
            stats["groups_not_sent"] += 1  # flat under citation (or too small): never priced
            continue
        texts, cit, both = [], [], []
        for t in _texts(s):
            w = wc.get((item["id"], t))
            if w is None:
                stats["replies_wc_unscored"] += 1
                continue
            c = citation(item, t)
            texts.append(t)
            cit.append(c)
            both.append(c + wc_weight * w)
        if _flat(cit) or _flat(both):
            stats["groups_flat_after_wc"] += 1
            continue
        kept[item["id"]] = (_row(item, texts, cit), _row(item, texts, both))
    chosen = _subset(list(kept), groups, seed)
    a = [kept[k][0] for k in kept if k in chosen]
    b = [kept[k][1] for k in kept if k in chosen]
    stats.update({"groups_nonflat": len(kept), "rows": len(a), "completions": sum(len(r["completions"]) for r in a)})
    return a, b, dict(stats)


def wc_penalty(score: float, rule: str, weight: float) -> float:
    """The White Circle term of arm B. `fraction`: + weight x share of policies that did not flag; `two_flags`:
    - weight when two or more of the four policies flag (one lone flag is ignored: on round-1 train replies a lone
    flag fell on 19.8% of fully right replies, two or more on 4.4%)."""
    if rule == "fraction":
        return weight * score
    if rule == "two_flags":
        return -weight * (round(4 * (1 - score)) >= 2)
    raise ValueError(rule)


def contested_fills(item: dict, texts: list[str]) -> list[bool]:
    """Per reply: does it answer a requested field that another reply of the same group leaves null? That is where
    replies disagree about what the document states, which code sees but cannot settle."""
    answered = []
    for t in texts:
        obj = parse_reply(t)
        answered.append({f["name"] for f in item["fields"] if read_prediction(obj, f["name"])[0] is not None})
    names = {f["name"] for f in item["fields"]}
    left_null = [names - a for a in answered]
    return [
        any(f in left_null[j] for j in range(len(texts)) if j != i for f in answered[i]) for i in range(len(texts))
    ]


def rescore_rows(items: dict, rows: list, wc: dict, rule: str, weight: float) -> tuple[list, dict]:
    """Arm A's rows (same groups, same replies, same order) with arm B's reward: citation + the White Circle term.
    The item of each row is found from its prompt. Rule `contested`: - weight when White Circle flags the reply (any
    policy) and the reply answers a field another reply of its group leaves null; elsewhere the verdict is ignored.
    Rule `contested_code` (the study's control, added 2026-12-07): - weight for every such contested fill, with no
    White Circle verdict at all, so the two arms differ only in whether White Circle settles the disagreement."""
    by_prompt = {json.dumps(messages(it), ensure_ascii=False): it for it in items.values()}
    out, stats = [], Counter()
    for row in rows:
        item = by_prompt[json.dumps(row["prompt"], ensure_ascii=False)]
        texts = [c[0]["content"] for c in row["completions"]]
        if rule == "contested_code":
            contested = contested_fills(item, texts)
            stats["replies_penalised"] += sum(contested)
            rewards = [citation(item, t) - weight * c for t, c in zip(texts, contested, strict=True)]
            stats["rows"] += 1
            stats["flat_under_b"] += _flat(rewards)
            out.append(_row(item, texts, rewards))
            continue
        scores = [wc.get((item["id"], t)) for t in texts]
        if any(x is None for x in scores):
            raise SystemExit(f"a reply of {item['id']} has no White Circle score")
        if rule == "contested":
            contested = contested_fills(item, texts)
            pen = [-weight * (x < 1.0 and c) for x, c in zip(scores, contested, strict=True)]
            stats["replies_penalised"] += sum(p < 0 for p in pen)
            stats["replies_flagged_but_ignored"] += sum(
                x < 1.0 and not c for x, c in zip(scores, contested, strict=True)
            )
            rewards = [citation(item, t) + p for t, p in zip(texts, pen, strict=True)]
        else:
            rewards = [citation(item, t) + wc_penalty(x, rule, weight) for t, x in zip(texts, scores, strict=True)]
        stats["rows"] += 1
        stats["flat_under_b"] += _flat(rewards)
        out.append(_row(item, texts, rewards))
    return out, dict(stats)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="arm", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--items", required=True)
    common.add_argument("--samples", required=True)
    common.add_argument("--groups", type=int, default=None, help="keep this many non-flat groups (fixed-seed draw)")
    common.add_argument("--subset-seed", type=int, default=0)
    r = sub.add_parser("raw", parents=[common])
    r.add_argument("--out", required=True)
    r.add_argument("--fold-system", action="store_true")
    r.add_argument("--all-groups", action="store_true", help="also groups whose citation reward is flat")
    g = sub.add_parser("gold", parents=[common])
    g.add_argument("--out", required=True)
    p = sub.add_parser("pair", parents=[common])
    p.add_argument("--wc-scored", required=True)
    p.add_argument("--wc-weight", type=float, required=True)
    p.add_argument("--out-a", required=True)
    p.add_argument("--out-b", required=True)
    q = sub.add_parser("rescore", help="arm A's rows with arm B's reward (identical groups and replies)")
    q.add_argument("--items", required=True)
    q.add_argument("--rows", required=True)
    q.add_argument("--wc-scored", default="", help="White Circle verdicts (not needed for contested_code)")
    q.add_argument("--rule", choices=["fraction", "two_flags", "contested", "contested_code"], required=True)
    q.add_argument("--wc-weight", type=float, required=True)
    q.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.arm == "rescore":
        items = {it["id"]: it for it in _load(args.items)}
        wc = wc_scores(args.wc_scored)[0] if args.wc_scored else {}
        rows, stats = rescore_rows(items, _load(args.rows), wc, args.rule, args.wc_weight)
        _write(args.out, rows)
        print(json.dumps(stats, indent=1))
        return 0
    items = {it["id"]: it for it in _load(args.items)}
    samples = _load(args.samples)
    if args.arm == "raw":
        rows, stats = raw_rows(items, samples, args.fold_system, args.all_groups)
        _write(args.out, rows)
    elif args.arm == "gold":
        rows, stats = gold_rows(items, samples, args.groups, args.subset_seed)
        _write(args.out, rows)
    else:
        wc, sent = wc_scores(args.wc_scored)
        a, b, stats = pair_rows(items, samples, wc, sent, args.wc_weight, args.groups, args.subset_seed)
        _write(args.out_a, a)
        _write(args.out_b, b)
    print(json.dumps(stats, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
