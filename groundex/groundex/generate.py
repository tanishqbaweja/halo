"""Make items: `python -m groundex.generate --split eval --seed 7 --n 300 --out eval.jsonl`.

The same split, seed and count give the same items on any machine. The train split uses only train layouts of the
train families; the eval split uses only eval layouts, plus families that never appear in training, so fresh eval
items are new layouts rather than near-copies of training rows.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import random
import sys
from typing import Any

from .core import ALT_SUFFIX, END, START, Family, Record, Value, evidence_for, strip_marks
from .families import FAMILIES
from .noise import page_furniture, scan_noise
from .padding import wrap

GENERATOR_VERSION = "0.2.2"
# The random stream is keyed by RNG_VERSION, not by the label above: 0.2.1 adds a train-only augmentation on its own
# stream, so every eval item (and every train item it does not touch) is the same as under 0.2.0; 0.2.2 adds the
# opt-in "hard" profile below on streams of its own, so the standard items are unchanged again.
RNG_VERSION = "0.2.0"

# Difficulty knobs. "standard" is what every split uses. "hard" (train split only) makes documents for RL prompts, on
# which the SFT model still errs: more scan noise and misread digits, more page furniture and wrapping text, and more
# requested fields that the document does not state.
PROFILES: dict[str, dict[str, Any]] = {
    "standard": {
        "p_scan": 0.3,
        "scan_rates": (0.02, 0.03, 0.04),
        "p_misread": 0.35,
        "max_misread": 3,
        "p_pages": 0.15,
        "p_before": 0.3,
        "p_after": 0.3,
        "absent": (1, 1, 2, 2, 3, 4),
        "present": (7, 15),
    },
    "hard": {
        "p_scan": 0.75,
        "scan_rates": (0.04, 0.06, 0.08),
        "p_misread": 0.6,
        "max_misread": 5,
        "p_pages": 0.4,
        "p_before": 0.7,
        "p_after": 0.7,
        "absent": (3, 4, 5, 6),
        "present": (6, 12),
    },
}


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


def _ocr_values(record: Record, family: Family, rng: random.Random, p: float = 0.35, max_n: int = 3) -> list[str]:
    """In a scanned document, let OCR misread one digit of a few dates and numbers ("1,234.5O" for "1,234.50").
    The gold value stays the true one; the document, and so the evidence, shows the misread text."""
    keys = [
        k
        for k, v in record.values.items()
        if family.spec(k).type in ("number", "integer", "date") and any(d in v.surface for d in _OCR_DIGITS)
    ]
    others = {v.surface for v in record.values.values()}
    changed = []
    for k in rng.sample(keys, len(keys)):
        if len(changed) == max_n or rng.random() > p:
            continue
        v = record.values[k]
        spots = [i for i, ch in enumerate(v.surface) if ch in _OCR_DIGITS]
        i = rng.choice(spots)
        surface = v.surface[:i] + _OCR_DIGITS[v.surface[i]] + v.surface[i + 1 :]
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


def _request(
    family: Family,
    stated: list[str],
    rng: random.Random,
    absent: tuple[int, ...] = (1, 1, 2, 2, 3, 4),
    present: tuple[int, int] = (7, 15),
) -> list[str]:
    """Which fields to ask for: mostly stated ones, plus a few the document does not state (gold null)."""
    unstated = [f.key for f in family.fields if f.key not in stated]
    n_absent = min(len(unstated), rng.choice(list(absent)))
    n_present = min(len(stated), rng.randint(*present))
    keys = rng.sample(stated, n_present) + rng.sample(unstated, n_absent)
    rng.shuffle(keys)
    return keys


def make_item(
    split: str, seed: int, index: int, families: tuple[Family, ...] = FAMILIES, profile: str = "standard"
) -> dict[str, Any]:
    if profile != "standard" and split != "train":
        raise ValueError(f"profile {profile!r} is for the train split only")
    P = PROFILES[profile]
    tag = "" if profile == "standard" else f"{profile}|"
    rng = random.Random(f"groundex|{RNG_VERSION}|{split}|{tag}{seed}|{index}")
    family = rng.choice(families_for(split, families))
    skins = (
        family.train_skins
        if split == "train"
        else (family.eval_skins + (family.train_skins if family.eval_only else ()))
    )
    skin = rng.choice(skins)
    record = family.sample(rng)
    noisy = rng.random() < P["p_scan"]
    misread = _ocr_values(record, family, rng, P["p_misread"], P["max_misread"]) if noisy else []
    marked = skin(record, rng)
    before, after = wrap(marked, split, rng, P["p_before"], P["p_after"])
    marked = before + marked + after
    pages = rng.random() < P["p_pages"]
    if pages:
        marked = page_furniture(marked, rng, header=f"{family.name.replace('_', ' ').title()} (continued)")
    if noisy:
        marked = scan_noise(marked, rng, rate=rng.choice(list(P["scan_rates"])))
    quoted = False
    if split == "train":  # its own stream: items it leaves alone stay exactly as generator 0.2.0 made them
        qrng = random.Random(f"groundex-quote|{split}|{tag}{seed}|{index}")
        quoted = qrng.random() < 0.12
        if quoted:
            marked = _quote_values(marked, qrng)
    document, spans = strip_marks(marked)
    alt_spans = {k[: -len(ALT_SUFFIX)]: spans.pop(k) for k in [k for k in spans if k.endswith(ALT_SUFFIX)]}
    missing = sorted(set(record.values) - set(spans))
    if missing:
        raise AssertionError(f"{family.name}/{skin.__name__} does not state {missing}")
    keys = _request(family, sorted(spans), rng, P["absent"], P["present"])
    fields, gold = [], {}
    used_names: set[str] = set()
    for key in keys:
        spec = family.spec(key)
        name = next(n for n in rng.sample(spec.names, len(spec.names)) if n not in used_names)
        used_names.add(name)
        field: dict[str, Any] = {
            "name": name,
            "key": key,
            "type": spec.type,
            "description": rng.choice(spec.descriptions),
        }
        if spec.options:
            field["options"] = list(spec.options)
        fields.append(field)
        if key in spans:
            v = record.values[key]
            gold[name] = {
                "value": v.value,
                "evidence": evidence_for(document, spans[key][0]),
                "surface": v.surface,
                "anchors": spans[key],
            }
            if key in alt_spans:
                gold[name]["alt_anchors"] = alt_spans[key]
        else:
            gold[name] = None
    item = {
        "id": f"{split}-{tag.rstrip('|') + '-' if tag else ''}{seed}-{index:06d}",
        "split": split,
        "seed": seed,
        "index": index,
        "generator": GENERATOR_VERSION,
        "family": family.name,
        "skin": skin.__name__,
        "noise": {
            "pages": pages,
            "scan": noisy,
            "quoted_values": quoted,
            "misread_values": misread,
            "cover_note": bool(before),
            "notes_after": bool(after),
        },
        "fields": fields,
        "document": document,
        "gold": gold,
    }
    if tag:
        item["profile"] = profile  # standard items keep exactly the keys they had
    return item


def generate(
    split: str, seed: int, n: int, start: int = 0, families: tuple[Family, ...] = FAMILIES, profile: str = "standard"
) -> list[dict[str, Any]]:
    return [make_item(split, seed, i, families, profile) for i in range(start, start + n)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--split", choices=["train", "eval"], required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--start", type=int, default=0, help="index of the first item (to extend a set)")
    ap.add_argument("--out", default="-", help="JSONL path, or - for stdout")
    ap.add_argument(
        "--profile",
        default="standard",
        choices=sorted(PROFILES),
        help="difficulty; 'hard' (train only) makes RL prompts",
    )
    args = ap.parse_args(argv)
    items = generate(args.split, args.seed, args.n, args.start, profile=args.profile)
    with contextlib.nullcontext(sys.stdout) if args.out == "-" else open(args.out, "w", encoding="utf-8") as out:
        for item in items:
            out.write(json.dumps(item, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
