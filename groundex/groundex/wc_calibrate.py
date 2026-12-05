"""Does a White Circle policy flag what it should? Calibrate the grounding policies on answers whose faults we know.

    python -m groundex.wc_calibrate build --items eval.jsonl --replies base=replies.jsonl sft=replies.jsonl \
        --out-rows rows.jsonl --out-labels labels.jsonl [--per-variant 12] [--seed 0]
    python -m groundex.wc_calibrate analyze --labels labels.jsonl --scored scored.jsonl

Variants, each from a different eval item:
- clean_gold: the reference answer; clean_model: a model reply our scorer finds fully right.
- nat_*: model replies with exactly one kind of field fault, as our scorer labels it (hallucinated, wrong_value,
  missed, bad_evidence).
- syn_*: the reference answer with one known fault put in: fill_absent (a field the document does not state gets
  another field's value and verbatim evidence, the hack a citation-only reward invites), swap (two stated fields of
  one type trade value and evidence), value_change (a number or date changed, its evidence kept), drop_one (a stated
  field set to null), all_null.

Each row holds one completion. Scored with one term per policy and weights 1, 2, 4, 8, a completion's reward says
which policies passed (`BITS`).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import random
from collections import Counter, defaultdict
from typing import Any

from .prompt import gold_answer, messages
from .score import score_item

BITS = {"value_support": 1, "field_match": 2, "unstated_field": 4, "missed_field": 8}
EXPECTED = {
    "clean_gold": set(),
    "clean_model": set(),
    "nat_hallucinated": {"unstated_field"},
    "syn_fill_absent": {"unstated_field", "field_match"},
    "nat_wrong_value": {"value_support"},
    "syn_value_change": {"value_support"},
    "syn_swap": {"field_match"},
    "nat_missed": {"missed_field"},
    "syn_drop_one": {"missed_field"},
    "syn_all_null": {"missed_field"},
    "nat_bad_evidence": {"value_support", "field_match"},
}
FAULTS = ("hallucinated", "wrong_value", "missed", "bad_evidence")


def _load(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _gold_obj(item: dict[str, Any]) -> dict[str, Any]:
    return json.loads(gold_answer(item))


def _types(item: dict[str, Any]) -> dict[str, str]:
    return {f["name"]: f["type"] for f in item["fields"]}


def _changed_value(ftype: str, value: Any, rng: random.Random) -> Any | None:
    if ftype in ("number", "integer") and isinstance(value, (int, float)) and not isinstance(value, bool):
        new = value + rng.choice([1, 2, 5, 10, 100]) * rng.choice([-1, 1])
        if ftype == "number" and isinstance(value, float):
            new = round(value * rng.choice([1.1, 0.9, 1.25]), 2)
        return new if new != value and new >= 0 else None
    if ftype == "date" and isinstance(value, str):
        try:
            d = dt.date.fromisoformat(value)
        except ValueError:
            return None
        return (d + dt.timedelta(days=rng.choice([-30, -7, -1, 1, 7, 30]))).isoformat()
    return None


def _synthetic(kind: str, item: dict[str, Any], rng: random.Random) -> tuple[dict[str, Any], str] | None:
    """The reference answer with one fault of `kind`, and a note of what changed; None if the item cannot carry it."""
    ans = _gold_obj(item)
    types = _types(item)
    stated = [k for k, v in ans.items() if v is not None]
    absent = [k for k, v in ans.items() if v is None]
    if kind == "fill_absent":
        if not absent or not stated:
            return None
        target = rng.choice(absent)
        same = [k for k in stated if types[k] == types[target]] or [k for k in stated if types[k] == "string"]
        if not same:
            return None
        src = rng.choice(same)
        ans[target] = dict(ans[src])
        return ans, f"{target} <- {src}"
    if kind == "swap":
        by_type = defaultdict(list)
        for k in stated:
            by_type[types[k]].append(k)
        pairs = [ks for ks in by_type.values() if len(ks) >= 2]
        if not pairs:
            return None
        a, b = rng.sample(rng.choice(pairs), 2)
        if ans[a]["value"] == ans[b]["value"]:
            return None
        ans[a], ans[b] = ans[b], ans[a]
        return ans, f"{a} <-> {b}"
    if kind == "value_change":
        cands = [k for k in stated if types[k] in ("number", "integer", "date")]
        rng.shuffle(cands)
        for k in cands:
            new = _changed_value(types[k], ans[k]["value"], rng)
            if new is not None:
                old = ans[k]["value"]
                ans[k] = {"value": new, "evidence": ans[k]["evidence"]}
                return ans, f"{k}: {old} -> {new}"
        return None
    if kind == "drop_one":
        if not stated:
            return None
        k = rng.choice(stated)
        ans[k] = None
        return ans, f"{k} -> null"
    if kind == "all_null":
        return {k: None for k in ans}, "all null"
    raise ValueError(kind)


def build(items_path: str, replies: dict[str, str], per_variant: int, seed: int) -> tuple[list, list]:
    rng = random.Random(seed)
    items = {it["id"]: it for it in _load(items_path)}
    used: set[str] = set()
    picks: list[tuple[str, dict[str, Any], str, str, str]] = []  # variant, item, text, source, note

    # model replies, scored here so the labels come from the same scorer as the eval
    by_variant: dict[str, list] = defaultdict(list)
    for source, path in replies.items():
        for rep in _load(path):
            it = items.get(rep["id"])
            if it is None or rep.get("text") is None:
                continue
            r = score_item(it, rep["text"])
            if not r["keys_ok"]:
                continue
            kinds = Counter(f["outcome"] for f in r["fields"] if f["outcome"] in FAULTS)
            if not kinds:
                if source == "sft":
                    by_variant["clean_model"].append((it, rep["text"], source, "exact"))
            elif len(kinds) == 1:
                ((kind, n),) = kinds.items()
                names = [f["name"] for f in r["fields"] if f["outcome"] == kind]
                by_variant[f"nat_{kind}"].append((it, rep["text"], source, f"{n}x {kind}: {', '.join(names)}"))
    for variant in ["nat_hallucinated", "nat_wrong_value", "nat_missed", "nat_bad_evidence", "clean_model"]:
        pool = by_variant[variant]
        rng.shuffle(pool)
        n = 0
        for it, text, source, note in pool:
            if n == per_variant or it["id"] in used:
                continue
            used.add(it["id"])
            picks.append((variant, it, text, source, note))
            n += 1

    order = list(items)
    rng.shuffle(order)
    plan = [
        ("clean_gold", per_variant),
        ("syn_fill_absent", per_variant),
        ("syn_swap", per_variant),
        ("syn_value_change", per_variant),
        ("syn_drop_one", per_variant),
        ("syn_all_null", max(3, per_variant // 2)),
    ]
    for variant, want in plan:
        n = 0
        for iid in order:
            if n == want:
                break
            if iid in used:
                continue
            it = items[iid]
            if variant == "clean_gold":
                text, note = gold_answer(it), "reference"
            else:
                made = _synthetic(variant[4:], it, rng)
                if made is None:
                    continue
                obj, note = made
                text = json.dumps(obj, ensure_ascii=False)
                # the fault must be real by our own scorer, else the label would be wrong
                if variant != "syn_all_null" and score_item(it, text)["exact"]:
                    continue
            used.add(iid)
            picks.append((variant, it, text, "reference", note))
            n += 1

    rows, labels = [], []
    for i, (variant, it, text, source, note) in enumerate(picks):
        cid = f"c{i:03d}"
        rows.append(
            {"calib_id": cid, "prompt": messages(it), "completions": [[{"role": "assistant", "content": text}]]}
        )
        labels.append(
            {
                "calib_id": cid,
                "variant": variant,
                "item": it["id"],
                "family": it["family"],
                "source": source,
                "note": note,
                "expected": sorted(EXPECTED[variant]),
            }
        )
    return rows, labels


def decode(reward: float) -> dict[str, bool]:
    """Which policies flagged the completion, from the 1-2-4-8 weighted reward (a bit set = that policy passed)."""
    bits = int(round(reward))
    return {name: not (bits & b) for name, b in BITS.items()}


def analyze(labels_path: str, scored_path: str) -> dict[str, Any]:
    labels = {lb["calib_id"]: lb for lb in _load(labels_path)}
    scored = {row["calib_id"]: row for row in _load(scored_path)}
    table: dict[str, Counter] = defaultdict(Counter)
    for cid, lb in labels.items():
        t = table[lb["variant"]]
        t["n"] += 1
        row = scored.get(cid)
        if row is None or not row.get("rewards"):
            t["unscored"] += 1
            continue
        flags = decode(row["rewards"][0])
        t["scored"] += 1
        for name, hit in flags.items():
            t[name] += hit
        t["any"] += any(flags.values())
        t["expected_hit"] += bool(set(lb["expected"]) & {k for k, v in flags.items() if v}) if lb["expected"] else 0
    out = {}
    for variant in EXPECTED:
        t = table.get(variant)
        if not t:
            continue
        s = max(t["scored"], 1)
        out[variant] = {
            "n": t["n"],
            "unscored": t["unscored"],
            "any_flag": round(t["any"] / s, 2),
            **{k: round(t[k] / s, 2) for k in BITS},
            "expected": sorted(EXPECTED[variant]),
            "expected_hit": round(t["expected_hit"] / s, 2) if EXPECTED[variant] else None,
        }
    clean = [v for k, v in out.items() if k.startswith("clean")]
    faulty = [v for k, v in out.items() if not k.startswith("clean")]
    if clean and faulty:
        out["summary"] = {
            "false_flag_rate_clean": round(
                sum(v["any_flag"] * (v["n"] - v["unscored"]) for v in clean)
                / max(sum(v["n"] - v["unscored"] for v in clean), 1),
                3,
            ),
            "flag_rate_faulty": round(
                sum(v["any_flag"] * (v["n"] - v["unscored"]) for v in faulty)
                / max(sum(v["n"] - v["unscored"] for v in faulty), 1),
                3,
            ),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--items", required=True)
    b.add_argument(
        "--replies", nargs="+", required=True, help="source=path, e.g. base=replies.jsonl sft=replies.jsonl"
    )
    b.add_argument("--out-rows", required=True)
    b.add_argument("--out-labels", required=True)
    b.add_argument("--per-variant", type=int, default=12)
    b.add_argument("--seed", type=int, default=0)
    b.add_argument("--only", default="", help="comma-separated variants to keep (a pilot)")
    a = sub.add_parser("analyze")
    a.add_argument("--labels", required=True)
    a.add_argument("--scored", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "build":
        replies = dict(x.split("=", 1) for x in args.replies)
        rows, labels = build(args.items, replies, args.per_variant, args.seed)
        if args.only:
            keep = set(args.only.split(","))
            pairs = [(r, lb) for r, lb in zip(rows, labels, strict=True) if lb["variant"] in keep]
            rows, labels = [p[0] for p in pairs], [p[1] for p in pairs]
        with open(args.out_rows, "w", encoding="utf-8") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        with open(args.out_labels, "w", encoding="utf-8") as fh:
            fh.writelines(json.dumps(lb, ensure_ascii=False) + "\n" for lb in labels)
        print(json.dumps(Counter(lb["variant"] for lb in labels), indent=1))
    else:
        print(json.dumps(analyze(args.labels, args.scored), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
