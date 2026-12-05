"""Data model: fields, gold values, document families, and the markup that records where a value is stated."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

FIELD_TYPES = ("string", "date", "number", "integer", "enum")
MAX_EVIDENCE_CHARS = 200

# Renderers wrap every stated value in these private-use characters: START key SEP text END. The generator strips
# them and keeps the character spans, so it knows exactly where the document states each field.
START, SEP, END = "", "", ""
ALT_SUFFIX = "#alt"  # marks a restatement of a field in other words: valid evidence, not the value's own text


@dataclass(frozen=True)
class FieldSpec:
    """One field a document family can be asked for.

    `names` are the keys a request may use for it (the first is canonical) and `descriptions` the ways a request
    may describe it, so the model learns the task rather than one fixed schema.
    """

    key: str
    type: str
    names: tuple[str, ...]
    descriptions: tuple[str, ...]
    options: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.type not in FIELD_TYPES:
            raise ValueError(f"{self.key}: unknown type {self.type}")
        if (self.type == "enum") != bool(self.options):
            raise ValueError(f"{self.key}: enum fields need options, other types none")


@dataclass(frozen=True)
class Value:
    """A gold value and the text that states it in the document (a date's "4 March 2025", an amount's "€ 12,50")."""

    value: Any
    surface: str


@dataclass
class Record:
    """What one document is about: values of its fields, plus free context the renderers use (names, line items...)."""

    values: dict[str, Value]
    context: dict[str, Any] = field(default_factory=dict)

    def has(self, key: str) -> bool:
        return key in self.values

    def m(self, key: str) -> str:
        """The value's text, marked as the place where the document states field `key`."""
        return mark(key, self.values[key].surface)

    def alt(self, key: str, text: str) -> str:
        """Mark `text` as another statement of field `key` in other words (a sentence that restates a status, say).
        Evidence quoting it counts too; the value's own text must still appear somewhere through m()."""
        if key not in self.values:
            raise KeyError(f"alt statement of {key}, which the record does not state")
        return mark(key + ALT_SUFFIX, text)


Skin = Callable[[Record, random.Random], str]


@dataclass(frozen=True)
class Family:
    """A kind of document: its fields, a record sampler, and layouts ("skins") split between train and eval."""

    name: str
    fields: tuple[FieldSpec, ...]
    sample: Callable[[random.Random], Record]
    train_skins: tuple[Skin, ...]
    eval_skins: tuple[Skin, ...]
    eval_only: bool = False

    def spec(self, key: str) -> FieldSpec:
        for f in self.fields:
            if f.key == key:
                return f
        raise KeyError(key)


def mark(key: str, text: str) -> str:
    return f"{START}{key}{SEP}{text}{END}"


def strip_marks(marked: str) -> tuple[str, dict[str, list[list[int]]]]:
    """Remove the markup; return the clean text and, per field key, the [start, end) spans where it is stated."""
    out: list[str] = []
    spans: dict[str, list[list[int]]] = {}
    pos = 0
    i = 0
    while i < len(marked):
        ch = marked[i]
        if ch == START:
            sep = marked.index(SEP, i)
            end = marked.index(END, sep)
            key, text = marked[i + 1 : sep], marked[sep + 1 : end]
            if START in text:
                raise ValueError("nested value markup")
            spans.setdefault(key, []).append([pos, pos + len(text)])
            out.append(text)
            pos += len(text)
            i = end + 1
            continue
        out.append(ch)
        pos += 1
        i += 1
    return "".join(out), spans


_ABBREV = {
    "dr",
    "mr",
    "mrs",
    "ms",
    "no",
    "st",
    "inc",
    "ltd",
    "co",
    "corp",
    "eg",
    "ie",
    "vs",
    "approx",
    "pty",
    "pte",
    "pvt",
    "jr",
    "sr",
    "prof",
    "dept",
    "ref",
    "tel",
    "nos",
    "vol",
    "art",
    "sec",
    "ave",
    "rd",
    "blvd",
    "inv",
    "acc",
    "accn",
    "reg",
    "ust",
    "nr",
    "attn",
    "fig",
    "est",
    "max",
    "min",
    "dob",
}


def _sentence_bounds(doc: str, lo: int, hi: int) -> list[tuple[int, int]]:
    """Sentences of doc[lo:hi]: a break after . ! ? when a space and a capital letter follow, the stop ends a word
    of two or more letters (or a number or a closing bracket), and that word is not a common abbreviation."""
    out, s = [], lo
    for i in range(lo + 1, hi - 2):
        if doc[i] not in ".!?" or doc[i + 1] != " " or not doc[i + 2].isupper():
            continue
        j = i
        while j > s and doc[j - 1].isalpha():
            j -= 1
        word = doc[j:i].lower()
        prev = doc[i - 1]
        if word:
            if len(word) < 2 or word in _ABBREV or (j > s and doc[j - 1] == "."):
                continue
        elif not (prev.isdigit() or prev in ")\"'%"):
            continue
        out.append((s, i + 1))
        s = i + 2
    out.append((s, hi))
    return [(a, b) for a, b in out if doc[a:b].strip()]


def _segment(doc: str, lo: int, hi: int, start: int, end: int) -> str | None:
    """The part of a line between runs of 3+ spaces that holds [start, end), when it holds more than the value."""
    left = doc.rfind("   ", lo, start)
    left = lo if left == -1 else left + 3
    right = doc.find("   ", end, hi)
    right = hi if right == -1 else right
    if (left, right) == (lo, hi) or sum(ch.isalpha() for ch in doc[left:start]) < 3:
        return None  # no wide gap, or no label before the value inside the segment (a table cell)
    return doc[left:right].strip()


def evidence_for(document: str, span: list[int]) -> str:
    """The reference evidence for a value stated at `span`: its line, or the sentence or a word window around it when
    the line is long. Always contains the whole span."""
    start, end = span
    if "\n" in document[start:end]:  # a multi-line value (an address block) is its own evidence
        return document[start:end]
    line_start = document.rfind("\n", 0, start) + 1
    line_end = document.find("\n", end)
    line_end = len(document) if line_end == -1 else line_end
    # prose: the sentence that holds the value
    bounds = _sentence_bounds(document, line_start, line_end)
    if len(bounds) > 1:
        for s, e in bounds:
            if s <= start and end <= e and e - s <= MAX_EVIDENCE_CHARS:
                return document[s:e].strip()
    # two-column layouts: the labelled segment between wide gaps, if it holds more than the value itself
    seg = _segment(document, line_start, line_end, start, end)
    if seg is not None:
        return seg
    if line_end - line_start <= MAX_EVIDENCE_CHARS:
        return document[line_start:line_end].strip()
    pad = max(0, (MAX_EVIDENCE_CHARS - (end - start)) // 2)
    left = max(line_start, start - pad)
    right = min(line_end, end + pad)
    while left < start and document[left - 1] not in " \n":
        left += 1
    while end < right < len(document) and document[right] not in " \n":
        right -= 1
    return document[left:right].strip()
