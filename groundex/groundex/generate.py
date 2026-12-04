"""Make items: `python -m groundex.generate --split eval --seed 7 --n 300 --out eval.jsonl`.

The same split, seed and count give the same items on any machine. The train split uses only train layouts of the
train families; the eval split uses only eval layouts, plus families that never appear in training, so fresh eval
items are new layouts rather than near-copies of training rows.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from typing import Any

from .core import Family, evidence_for, strip_marks
from .families import FAMILIES
from .noise import page_furniture, scan_noise

GENERATOR_VERSION = "0.1.0"


def families_for(split: str, families: tuple[Family, ...] = FAMILIES) -> list[Family]:
    if split == "train":
        return [f for f in families if not f.eval_only]
    if split == "eval":
        return list(families)
    raise ValueError(f"unknown split {split!r}")


def _request(family: Family, stated: list[str], rng: random.Random) -> list[str]:
    """Which fields to ask for: mostly stated ones, plus a few the document does not state (gold null)."""
    unstated = [f.key for f in family.fields if f.key not in stated]
    n_absent = min(len(unstated), rng.choice([0, 1, 1, 2, 2, 3]))
    n_present = min(len(stated), rng.randint(5, 12))
    keys = rng.sample(stated, n_present) + rng.sample(unstated, n_absent)
    rng.shuffle(keys)
    return keys


def make_item(split: str, seed: int, index: int, families: tuple[Family, ...] = FAMILIES) -> dict[str, Any]:
    rng = random.Random(f"groundex|{GENERATOR_VERSION}|{split}|{seed}|{index}")
    family = rng.choice(families_for(split, families))
    skins = family.train_skins if split == "train" else (family.eval_skins + (family.train_skins if family.eval_only else ()))
    skin = rng.choice(skins)
    record = family.sample(rng)
    marked = skin(record, rng)
    pages = rng.random() < 0.15
    if pages:
        marked = page_furniture(marked, rng, header=f"{family.name.replace('_', ' ').title()} (continued)")
    noisy = rng.random() < 0.2
    if noisy:
        marked = scan_noise(marked, rng, rate=rng.choice([0.01, 0.02, 0.03]))
    document, spans = strip_marks(marked)
    missing = sorted(set(record.values) - set(spans))
    if missing:
        raise AssertionError(f"{family.name}/{skin.__name__} does not state {missing}")
    keys = _request(family, sorted(spans), rng)
    fields, gold = [], {}
    used_names: set[str] = set()
    for key in keys:
        spec = family.spec(key)
        name = next(n for n in rng.sample(spec.names, len(spec.names)) if n not in used_names)
        used_names.add(name)
        field: dict[str, Any] = {"name": name, "key": key, "type": spec.type,
                                 "description": rng.choice(spec.descriptions)}
        if spec.options:
            field["options"] = list(spec.options)
        fields.append(field)
        if key in spans:
            v = record.values[key]
            gold[name] = {"value": v.value, "evidence": evidence_for(document, spans[key][0]),
                          "surface": v.surface, "anchors": spans[key]}
        else:
            gold[name] = None
    return {
        "id": f"{split}-{seed}-{index:06d}", "split": split, "seed": seed, "index": index,
        "generator": GENERATOR_VERSION, "family": family.name, "skin": skin.__name__,
        "noise": {"pages": pages, "scan": noisy}, "fields": fields, "document": document, "gold": gold,
    }


def generate(split: str, seed: int, n: int, start: int = 0,
             families: tuple[Family, ...] = FAMILIES) -> list[dict[str, Any]]:
    return [make_item(split, seed, i, families) for i in range(start, start + n)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--split", choices=["train", "eval"], required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--start", type=int, default=0, help="index of the first item (to extend a set)")
    ap.add_argument("--out", default="-", help="JSONL path, or - for stdout")
    args = ap.parse_args(argv)
    items = generate(args.split, args.seed, args.n, args.start)
    out = sys.stdout if args.out == "-" else open(args.out, "w", encoding="utf-8")
    try:
        for item in items:
            out.write(json.dumps(item, ensure_ascii=False) + "\n")
    finally:
        if out is not sys.stdout:
            out.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
