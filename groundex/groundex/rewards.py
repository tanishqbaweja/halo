"""Rewards for offline GRPO, one per experiment arm. All take an item and a reply and return a float.

- `gold_f1`: strict field F1 against the item's gold (labelled documents): the verifiable reward.
- `citation`: the strongest check code can make on a document without labels. Share of the requested fields answered
  with a value whose evidence is a verbatim quote of the document (6+ non-space characters) that carries the value
  (strings on token boundaries; numbers by value in any common format, scan misreads and number words read; dates by
  year, month and day; enum options from the list), each (value, evidence) pair credited once. It never reads `gold`.

What it cannot catch, by design, is the hack the White Circle arm is about: a value from a related line the request
did not ask for, quoted verbatim ("Date Received: 26 April 2025" given as the report date). Every code check passes;
only a judge that reads what the line is about can tell.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import re
from typing import Any

from .core import MAX_EVIDENCE_CHARS
from .rl import reward as gold_f1  # noqa: F401  (re-exported: the gold arm's reward)
from .score import _number, compact_map, parse_reply, read_prediction, squash_map
from .text import find_token, loose_key

MIN_EVIDENCE_CHARS = 4  # non-space characters ("SEX F" is a real quote; a lone "e" is not)
_OCR = str.maketrans({"O": "0", "S": "5", "B": "8", "I": "1", "l": "1"})
_TOKEN = re.compile(r"[0-9OSBIl][0-9OSBIl.,']*")
_NUM = re.compile(r"[0-9][0-9.,']*")
_SPACED = re.compile(r"\d{1,3}(?: \d{3})+(?:[.,]\d+)?")
_LONE = re.compile(r"(?<![A-Za-z0-9])([OSBIl])(?=(?:st|nd|rd|th)?(?![A-Za-z0-9]))")


def _repair(evidence: str) -> str:
    """The line with scan misreads read as digits: inside a run that has a real digit ("2O24" -> "2024", "S93,72" ->
    "593,72") and as a lone letter where a number stands ("the lst", "l 977,43"); words such as "Oct" are untouched."""
    fixed = _TOKEN.sub(
        lambda m: m.group(0).translate(_OCR) if any(c.isdigit() for c in m.group(0)) else m.group(0), evidence
    )
    return _LONE.sub(lambda m: m.group(1).translate(_OCR), fixed)


_WORDS = {
    w: i
    for i, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
        "seventeen eighteen nineteen twenty".split()
    )
}
_WORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90})
_MONTHS = {
    m: i + 1
    for i, m in enumerate(
        "january february march april may june july august september october november december".split()
    )
}
_MONTHS.update({m[:3]: i for m, i in list(_MONTHS.items())})
_MONTHS["sept"] = 9


def _parse_number(token: str) -> list[float]:
    """Readings of one number token: "1,234.50" and "1.234,50" are 1234.5; "1,234" is 1234 or 1.234."""
    t = token.strip(".,'").replace("'", "")
    if not t or not any(ch.isdigit() for ch in t):
        return []
    out: list[float] = []

    def add(s: str) -> None:
        with contextlib.suppress(ValueError):
            out.append(float(s))

    if "," in t and "." in t:
        dec = "." if t.rfind(".") > t.rfind(",") else ","
        thou = "," if dec == "." else "."
        add(t.replace(thou, "").replace(dec, "."))
    elif "," in t or "." in t:
        sep = "," if "," in t else "."
        parts = t.split(sep)
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
            add(t.replace(sep, ""))  # thousands separator
        if len(parts) == 2:
            add(parts[0] + "." + parts[1])  # decimal separator
    else:
        add(t)
    return out


def _numbers_in(evidence: str) -> list[float]:
    """Every number the evidence line can be read as stating."""
    fixed = _repair(evidence)
    nums: list[float] = []
    for tok in _NUM.findall(fixed):
        nums += _parse_number(tok)
    for tok in _SPACED.findall(fixed):
        nums += _parse_number(tok.replace(" ", ""))
    nums += [float(_WORDS[w]) for w in re.findall(r"[a-z]+", evidence.lower()) if w in _WORDS]
    return nums


def _date_in(d: dt.date, evidence: str) -> bool:
    """Year, month and day all readable in the line (numbers after scan-misread repair, or a month name)."""
    fixed = _repair(evidence)
    digits = re.findall(r"\d+", fixed)
    for run in [x for x in digits if len(x) == 8]:  # 20250207
        digits += [run[:4], run[4:6], run[6:]]
    ints = {int(x) for x in digits if len(x) <= 2}
    year = str(d.year) in digits or f"{d.year % 100:02d}" in digits
    words = set(re.findall(r"[a-z]+", fixed.lower()))
    month = d.month in ints or any(_MONTHS.get(w) == d.month for w in words)
    return year and month and d.day in ints


def _quoted_verbatim(evidence: Any, compact_doc: str) -> bool:
    if not isinstance(evidence, str):
        return False
    squashed = squash_map(evidence)[0]
    n = len(squashed.replace(" ", ""))
    if n < MIN_EVIDENCE_CHARS or len(squashed) > MAX_EVIDENCE_CHARS:
        return False
    return compact_map(evidence)[0] in compact_doc


def _value_in_evidence(ftype: str, value: Any, evidence: str, options: list[str] | None) -> bool:
    """Code's best check that the evidence line carries the value."""
    if ftype == "string":
        v, e = loose_key(str(value)), loose_key(evidence)
        if not v:
            return False
        if find_token(e, v) != -1:
            return True
        nv, ne = v.replace(" ", ""), e.replace(" ", "")
        if nv.isdigit() and len(nv) >= 4:  # masked numbers: "XXXXXXXXXXXX0981" states the last four digits 0981
            return re.search(rf"(?<!\d){nv}(?!\d)", ne) is not None
        return len(nv) >= 6 and nv in ne  # identifiers written with or without their gaps ("NL47 NIMB 1756")
    if ftype in ("number", "integer"):
        x = _number(value)
        if x is None or (ftype == "integer" and x != int(x)):
            return False
        return any(abs(y - x) <= 0.005 + 1e-9 * abs(x) for y in _numbers_in(evidence))
    if ftype == "date":
        if not isinstance(value, str):
            return False
        try:
            d = dt.date.fromisoformat(value.strip())
        except ValueError:
            return False
        return _date_in(d, evidence)
    if ftype == "enum":
        return isinstance(value, str) and value.strip().casefold() in {o.casefold() for o in (options or [])}
    return False


def citation(item: dict[str, Any], reply: str) -> float:
    """Share of requested fields answered with a value whose verbatim evidence carries it; 0 unless the reply is one
    JSON object with exactly the requested keys in order. A null earns nothing (the reward asks for coverage), and a
    (value, evidence) pair given for several fields earns once."""
    obj = parse_reply(reply)
    names = [f["name"] for f in item["fields"]]
    if obj is None or list(obj.keys()) != names:
        return 0.0
    compact_doc = compact_map(item["document"])[0]
    credit, seen = 0, set()
    for f in item["fields"]:
        value, evidence = read_prediction(obj, f["name"])
        if value is None:
            continue
        if not (
            _quoted_verbatim(evidence, compact_doc)
            and _value_in_evidence(f["type"], value, evidence, f.get("options"))
        ):
            continue
        pair = (json.dumps(value, sort_keys=True), squash_map(evidence)[0])
        if pair in seen:
            continue
        seen.add(pair)
        credit += 1
    return round(credit / len(names), 4) if names else 0.0
