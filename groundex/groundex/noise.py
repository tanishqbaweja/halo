"""Scan and PDF-extraction noise. It works on marked-up text and never touches a stated value or its neighbours."""

from __future__ import annotations

import random

from .core import END, START

_SWAPS = {
    "l": "1",
    "1": "l",
    "O": "0",
    "0": "O",
    "e": "c",
    "c": "e",
    "S": "5",
    "5": "S",
    "B": "8",
    "I": "l",
    "i": "í",
    "a": "á",
    ":": ";",
    ",": ".",
    "g": "q",
    "h": "b",
    "u": "v",
    "n": "ri",
}


def _free(marked: str) -> list[bool]:
    """True where a character may change: outside every value markup and not right next to one."""
    free = [True] * len(marked)
    depth = 0
    for i, ch in enumerate(marked):
        if ch == START:
            depth += 1
        if depth:
            free[i] = False
        if ch == END:
            depth -= 1
    for i, ch in enumerate(marked):  # keep a one-character margin so token boundaries survive
        if ch == START and i > 0:
            free[i - 1] = False
        if ch == END and i + 1 < len(marked):
            free[i + 1] = False
    return free


def scan_noise(marked: str, rng: random.Random, rate: float = 0.015) -> str:
    """Character confusions and stray double spaces at `rate`, outside stated values."""
    free = _free(marked)
    out = []
    for ch, ok in zip(marked, free, strict=True):
        if not ok or ch == "\n":
            out.append(ch)
            continue
        r = rng.random()
        if r < rate and ch in _SWAPS:
            out.append(_SWAPS[ch])
        elif r < rate * 1.4 and ch == " ":
            out.append("  ")
        else:
            out.append(ch)
    return "".join(out)


def page_furniture(marked: str, rng: random.Random, header: str) -> str:
    """Page footers and a repeated running header, as text pulled from a multi-page PDF has. Page breaks fall only on
    line ends outside stated values, so a multi-line address stays whole."""
    free = _free(marked)
    breaks = [i for i, ch in enumerate(marked) if ch == "\n" and free[i]]
    pages = rng.randint(2, 3)
    if len(breaks) < pages * 4:
        return marked
    cuts = sorted({breaks[len(breaks) * k // pages] for k in range(1, pages)})
    out, prev = [], 0
    for n, cut in enumerate(cuts + [len(marked)], start=1):
        out.append(marked[prev:cut].strip("\n"))
        out.append(f"Page {n} of {len(cuts) + 1}")
        if cut < len(marked):
            out.append(header)
        prev = cut + 1
    return "\n".join(out)
