"""Text normalisation shared by the generator and the scorer, so both agree on what "verbatim" means."""

from __future__ import annotations

import re
import unicodedata

_WS = re.compile(r"\s+")


def squash(text: str) -> str:
    """Collapse every run of whitespace (newlines included) to one space and strip the ends."""
    return _WS.sub(" ", text).strip()


def loose_key(text: str) -> str:
    """Comparison key for free-text values: NFKC, case-folded, punctuation dropped, whitespace collapsed.

    "Northwind Logistics GmbH." and "northwind logistics gmbh" compare equal; so do one-line and multi-line
    renderings of the same address.
    """
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(ch if ch.isalnum() else " " for ch in text)
    return squash(text)


def find_token(haystack: str, needle: str, start: int = 0) -> int:
    """Index of `needle` in `haystack` at token boundaries, or -1.

    A boundary means the neighbouring characters are not letters or digits, and a number is not cut out of a
    longer number: "12" is not found inside "12.50" or "112", "2025" is found in "2025-03-04".
    """
    if not needle:
        return -1
    i = haystack.find(needle, start)
    while i != -1:
        before = haystack[i - 1] if i > 0 else ""
        after = haystack[i + len(needle)] if i + len(needle) < len(haystack) else ""
        after2 = haystack[i + len(needle) + 1] if i + len(needle) + 1 < len(haystack) else ""
        ok_before = not (before.isalnum() and needle[0].isalnum())
        if ok_before and before in ".," and needle[0].isdigit() and i > 1 and haystack[i - 2].isdigit():
            ok_before = False
        ok_after = not (after.isalnum() and needle[-1].isalnum())
        if ok_after and after in ".," and needle[-1].isdigit() and after2.isdigit():
            ok_after = False
        if ok_before and ok_after:
            return i
        i = haystack.find(needle, i + 1)
    return -1


def contains_token(haystack: str, needle: str) -> bool:
    return find_token(haystack, needle) != -1
