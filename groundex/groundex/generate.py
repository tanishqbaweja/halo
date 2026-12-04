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

from .core import ALT_SUFFIX, END, START, Family, Record, Value, evidence_for, strip_marks
from .families import FAMILIES
from .noise import page_furniture, scan_noise
from .padding import wrap

GENERATOR_VERSION = "0.2.1"
# The random stream is keyed by RNG_VERSION, not by the label above: 0.2.1 adds a train-only augmentation on its own
# stream, so every eval item (and every train item it does not touch) is the same as under 0.2.0.
RNG_VERSION = "0.2.0"


def _quote_values(marked: str, rng: random.Random) -> str:
    """Wrap some stated values in double quotes, as CSV and JSON exports do. The quotes sit outside the value's markup,
    so gold values and anchors are unchanged; the evidence then holds quotes the answer must escape correctly."""
    out, i = [], 0
    while True:
        j = marked.find(START, i)
        if j == -1:
            out.append(marked[i:])
            return "".join(out)
        k = marked.index(END, j) + 1
        out.append(marked[i:j])
        piece = marked[j:k]
        out.append(f'"{piece}"' if rng.random() < 0.6 else piece)
        i = k

_OCR_DIGITS = {"0": "O", "1": "l", "5": "S", "8": "B"}


def _ocr_values(record: Record, family: Family, rng: random.Random) -> list[str]:
    """In a scanned document, let OCR misread one digit of a few dates and numbers ("1,234.5O" for "1,234.50").
    The gold value stays the true one; the document, and so the evidence, shows the misread text."""
    keys = [k for k, v in record.values.items()
            if family.spec(k).type in ("number", "integer", "date") and any(d in v.surface for d in _OCR_DIGITS)]
    others = {v.surface for v in record.values.values()}
    changed = []
    for k in rng.sample(keys, len(keys)):
        if len(changed) == 3 or rng.random() > 0.35:
            continue
        v = record.values[k]
        spots = [i for i, ch in enumerate(v.surface) if ch in _OCR_DIGITS]
        i = rng.choice(spots)
        surface = v.surface[:i] + _OCR_DIGITS[v.surface[i]] + v.surface[i + 1:]
        if surface not in others:
            record.values[k] = Value(v.value, surface)
            changed.append(k)
    return changed


def families_for(split: str, families: tuple[Family, ...] = FAMILIES) -> list[Family]:
    if split == "train":
        return [f for f in families if not f.eval_only]
    if split == "eval":
        return list(families)
    raise ValueError(f"unknown split {split!r}")


def _request(family: Family, stated: list[str], rng: random.Random) -> list[str]:
    """Which fields to ask for: mostly stated ones, plus a few the document does not state (gold null)."""
    unstated = [f.key for f in family.fields if f.key not in stated]
    n_absent = min(len(unstated), rng.choice([1, 1, 2, 2, 3, 4]))
    n_present = min(len(stated), rng.randint(7, 15))
    keys = rng.sample(stated, n_present) + rng.sample(unstated, n_absent)
    rng.shuffle(keys)
    return keys


def make_item(split: str, seed: int, index: int, families: tuple[Family, ...] = FAMILIES) -> dict[str, Any]:
    rng = random.Random(f"groundex|{RNG_VERSION}|{split}|{seed}|{index}")
    family = rng.choice(families_for(split, families))
    skins = family.train_skins if split == "train" else (family.eval_skins + (family.train_skins if family.eval_only else ()))
    skin = rng.choice(skins)
    record = family.sample(rng)
    noisy = rng.random() < 0.3
    misread = _ocr_values(record, family, rng) if noisy else []
    marked = skin(record, rng)
    before, after = wrap(marked, split, rng)
    marked = before + marked + after
    pages = rng.random() < 0.15
    if pages:
        marked = page_furniture(marked, rng, header=f"{family.name.replace('_', ' ').title()} (continued)")
    if noisy:
        marked = scan_noise(marked, rng, rate=rng.choice([0.02, 0.03, 0.04]))
    quoted = False
    if split == "train":  # its own stream: items it leaves alone stay exactly as generator 0.2.0 made them
        qrng = random.Random(f"groundex-quote|{split}|{seed}|{index}")
        quoted = qrng.random() < 0.12
        if quoted:
            marked = _quote_values(marked, qrng)
    document, spans = strip_marks(marked)
    alt_spans = {k[: -len(ALT_SUFFIX)]: spans.pop(k) for k in [k for k in spans if k.endswith(ALT_SUFFIX)]}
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
            if key in alt_spans:
                gold[name]["alt_anchors"] = alt_spans[key]
        else:
            gold[name] = None
    return {
        "id": f"{split}-{seed}-{index:06d}", "split": split, "seed": seed, "index": index,
        "generator": GENERATOR_VERSION, "family": family.name, "skin": skin.__name__,
        "noise": {"pages": pages, "scan": noisy, "quoted_values": quoted, "misread_values": misread, "cover_note": bool(before),
                  "notes_after": bool(after)},
        "fields": fields, "document": document, "gold": gold,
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
