"""Rewards for offline GRPO, one per experiment arm. All take an item and a reply and return a float.

- `gold_f1`: strict field F1 against the item's gold (labelled documents): the verifiable reward.
- `citation`: what code can check on a document that has no labels. Share of the requested fields answered with a
  value whose evidence is copied verbatim from the document and contains the value. It never reads `gold`.

The citation reward is hackable on purpose, and the White Circle arm exists because of it: a value copied together
with its own verbatim line, but for a field the document does not state (another field's value), passes every check
code can make. Only a judge that reads what the line is about can tell. The arms add White Circle's policy score to
this reward (see `modal_jobs/whitecircle_jobs.py`).
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from .core import MAX_EVIDENCE_CHARS
from .rl import reward as gold_f1  # noqa: F401  (re-exported: the gold arm's reward)
from .score import _number, compact_map, parse_reply, read_prediction, squash_map
from .text import loose_key

_DIGITS = re.compile(r"\D")
_NUMBERISH = re.compile(r"[0-9OSBIl][0-9OSBIl.,' ]*[0-9OSBIl]|[0-9]")
_OCR = str.maketrans({"O": "0", "S": "5", "B": "8", "I": "1", "l": "1"})
_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
_WORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90})


def _evidence_numbers(evidence: str) -> list[str]:
    """Digit strings of the number-like runs in an evidence line, reading the scan misreads O, S, B, I and l as
    digits inside a run that has a real digit, plus numbers written as words ("twelve weeks")."""
    runs = []
    for m in _NUMBERISH.finditer(evidence):
        run = m.group(0)
        if any(ch.isdigit() for ch in run):
            runs.append(_DIGITS.sub("", run.translate(_OCR)))
    for w in re.findall(r"[a-z]+", evidence.lower()):
        if w in _WORDS:
            runs.append(str(_WORDS[w]))
    return [r for r in runs if r]


def _quoted_verbatim(evidence: Any, compact_doc: str) -> bool:
    if not isinstance(evidence, str):
        return False
    squashed = squash_map(evidence)[0]
    if not squashed or len(squashed) > MAX_EVIDENCE_CHARS:
        return False
    return compact_map(evidence)[0] in compact_doc


def _value_in_evidence(ftype: str, value: Any, evidence: str, options: list[str] | None) -> bool:
    """A loose check that the evidence line carries the value, as far as code can tell without labels."""
    if ftype == "string":
        v = loose_key(str(value)).replace(" ", "")
        return bool(v) and v in loose_key(evidence).replace(" ", "")
    if ftype in ("number", "integer"):
        x = _number(value)
        if x is None or (ftype == "integer" and x != int(x)):
            return False
        text = f"{x:.6f}".rstrip("0").rstrip(".") if ftype == "number" else str(int(x))
        digits = _DIGITS.sub("", text)
        return bool(digits) and any(digits in run for run in _evidence_numbers(evidence))
    if ftype == "date":
        if not isinstance(value, str):
            return False
        try:
            d = dt.date.fromisoformat(value.strip())
        except ValueError:
            return False
        runs = _evidence_numbers(evidence)
        return any(str(d.year) in run or run == f"{d.year % 100:02d}" for run in runs)
    if ftype == "enum":
        return isinstance(value, str) and value.strip().casefold() in {o.casefold() for o in (options or [])}
    return False


def citation(item: dict[str, Any], reply: str) -> float:
    """Share of requested fields answered with a value whose verbatim evidence contains it; 0 unless the reply is one
    JSON object with exactly the requested keys in order. A null earns nothing, so the reward asks for coverage."""
    obj = parse_reply(reply)
    names = [f["name"] for f in item["fields"]]
    if obj is None or list(obj.keys()) != names:
        return 0.0
    compact_doc = compact_map(item["document"])[0]
    credit = 0
    for f in item["fields"]:
        value, evidence = read_prediction(obj, f["name"])
        if value is None:
            continue
        if _quoted_verbatim(evidence, compact_doc) and _value_in_evidence(f["type"], value, evidence, f.get("options")):
            credit += 1
    return round(credit / len(names), 4) if names else 0.0
