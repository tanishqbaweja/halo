"""Layout helpers for skins. They measure text without the value markup, so columns line up in the clean document."""

from __future__ import annotations

import random

from .core import END, START, strip_marks


def upper_unmarked(s: str) -> str:
    """Upper-case the text around stated values, leaving the values and their markup as they are."""
    out, depth = [], 0
    for ch in s:
        if ch == START:
            depth += 1
        out.append(ch if depth else ch.upper())
        if ch == END:
            depth -= 1
    return "".join(out)


def vlen(s: str) -> int:
    """Visible length: the length the text will have once the markup is stripped."""
    return len(strip_marks(s)[0])


def pad(s: str, width: int, right: bool = False) -> str:
    gap = " " * max(0, width - vlen(s))
    return gap + s if right else s + gap


def pick(rng: random.Random, *options: str) -> str:
    return rng.choice(options)


def kv_lines(rng: random.Random, pairs: list[tuple[str, str]], style: str | None = None) -> list[str]:
    """Label/value lines in one of several house styles."""
    style = style or rng.choice(["colon", "aligned", "dots", "dash"])
    if not pairs:
        return []
    width = max(len(label) for label, _ in pairs)
    out = []
    for label, value in pairs:
        if style == "colon":
            out.append(f"{label}: {value}")
        elif style == "aligned":
            out.append(f"{label + ':':<{width + 2}}{value}")
        elif style == "dots":
            out.append(f"{label} {'.' * (width - len(label) + 6)} {value}")
        else:
            out.append(f"{label} - {value}")
    return out


def table(rng: random.Random, headers: list[str], rows: list[list[str]], style: str | None = None) -> list[str]:
    """A table as text: markdown pipes, space-aligned columns, or the ragged columns PDF extraction produces."""
    style = style or rng.choice(["pipe", "spaces", "ragged"])
    widths = [max([len(h)] + [vlen(r[i]) for r in rows]) for i, h in enumerate(headers)]
    if style == "pipe":
        out = [
            "| " + " | ".join(pad(h, widths[i]) for i, h in enumerate(headers)) + " |",
            "|" + "|".join("-" * (w + 2) for w in widths) + "|",
        ]
        out += ["| " + " | ".join(pad(c, widths[i]) for i, c in enumerate(r)) + " |" for r in rows]
        return out
    if style == "spaces":
        out = ["  ".join(pad(h, widths[i]) for i, h in enumerate(headers)).rstrip()]
        out.append("-" * (sum(widths) + 2 * (len(widths) - 1)))
        out += ["  ".join(pad(c, widths[i], right=i > 0) for i, c in enumerate(r)).rstrip() for r in rows]
        return out
    out = [" ".join(headers)]
    out += [(" " * rng.randint(1, 3)).join(r) for r in rows]
    return out


def two_columns(left: list[str], right: list[str], gap: int = 6) -> list[str]:
    """Two blocks side by side, as text extraction of a two-column page interleaves them line by line."""
    width = max([vlen(s) for s in left] + [0]) + gap
    n = max(len(left), len(right))
    left = left + [""] * (n - len(left))
    right = right + [""] * (n - len(right))
    return [(pad(a, width) + b).rstrip() for a, b in zip(left, right, strict=True)]
