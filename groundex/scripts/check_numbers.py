"""Check every decimal number and percentage in the public texts against the results files.

    python scripts/check_numbers.py [--texts <file> ...]

The public texts (default: the writeup's main page and full report, both cards, groundex/README.md and competition/SUBMISSION.md)
are scanned for decimals (0.927, 0.9255) and percentages (3.65%, 81.8%). Each must equal, at the precision it
is written with, some number in the results: results/*.json, the manifest's result points, the experiment log
(results/EXPERIMENTS.md), or the two logged replies to the writeup's worked example (field values quoted from them).
A number that matches nothing is printed with its context; the exit code is the count of
such numbers. Integers (counts, years, sizes) are not checked, and a match says nothing about whether the number
sits in the right sentence: read the flagged list, then the texts.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent  # groundex/
REPO = HERE.parent
DEFAULT_TEXTS = [
    HERE / "writeup" / "index.html",
    HERE / "writeup" / "full.html",
    HERE / "cards" / "MODEL_CARD.md",
    HERE / "cards" / "DATASET_CARD.md",
    HERE / "README.md",
    REPO / "competition" / "SUBMISSION.md",
]
WORKED_EXAMPLE_DOC = "real-0006"  # the EPA sample leave and earnings statement
WORKED_EXAMPLE_REPLIES = [
    "results/runs/20261205-eval-real/replies-base.jsonl",  # base model
    "results/runs/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl",  # groundex (SFT v3)
]
NUM = re.compile(r"(?<![\w.])(-?\d+\.\d+|\d+)(\s?%)?(?![\w.]*\d)")
DEC = re.compile(r"-?\d+(?:\.\d+)?")


def known_numbers() -> set[Decimal]:
    out: set[Decimal] = set()

    def walk(o: object) -> None:
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            out.add(Decimal(repr(o)))
        elif isinstance(o, str):
            out.update(Decimal(x) for x in DEC.findall(o))

    for p in sorted((HERE / "results").glob("*.json")):
        walk(json.loads(p.read_text(encoding="utf-8")))
    manifest = (REPO / "competition" / "submission.yaml").read_text(encoding="utf-8")
    out.update(Decimal(x) for x in DEC.findall(manifest.split("\nresult:", 1)[1].split("\n# ---", 1)[0]))
    out.update(Decimal(x) for x in DEC.findall((HERE / "results" / "EXPERIMENTS.md").read_text(encoding="utf-8")))
    # the writeup's worked example quotes field values from the two logged replies to that document
    for path in WORKED_EXAMPLE_REPLIES:
        for line in (HERE / path).read_text(encoding="utf-8").splitlines():
            if line.strip() and json.loads(line)["id"] == WORKED_EXAMPLE_DOC:
                out.update(Decimal(x) for x in DEC.findall(json.loads(line)["text"]))
    return out


def matches(token: str, percent: bool, known: set[Decimal]) -> bool:
    t = Decimal(token)
    places = Decimal(1).scaleb(t.as_tuple().exponent)  # 0.001 for "0.927"
    for k in known:
        for v in (k, k * 100) if percent else (k,):
            if v.quantize(places, rounding=ROUND_HALF_UP) == t:
                return True
    return False


def text_of(path: Path) -> str:
    """The text to check: code blocks (commands, the format illustration) and section numbers left out."""
    s = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        s = re.sub(r"<style.*?</style>", " ", s, flags=re.S)
        s = re.sub(r"<pre.*?</pre>", " ", s, flags=re.S)
        s = re.sub(r"(<h[1-6][^>]*>)\s*\d+(?:\.\d+)*\.?\s", r"\1", s)
        s = re.sub(r"<[^>]+>", " ", s)
        s = s.replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&")
    else:
        s = re.sub(r"```.*?```", " ", s, flags=re.S)
    return s


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--texts", nargs="*", default=[str(p) for p in DEFAULT_TEXTS])
    args = ap.parse_args()
    known = known_numbers()
    bad = 0
    for name in args.texts:
        path = Path(name)
        text = text_of(path)
        checked = 0
        for m in NUM.finditer(text):
            token, pct = m.group(1), bool(m.group(2))
            if "." not in token and not pct:
                continue  # integers are not checked
            checked += 1
            if not matches(token, pct, known):
                bad += 1
                ctx = " ".join(text[max(0, m.start() - 60) : m.end() + 30].split())
                print(f"{path.name}: {token}{'%' if pct else ''} not found in the results  | ...{ctx}...")
        print(f"{path.name}: {checked} numbers checked")
    print(f"unmatched: {bad}")
    return min(bad, 100)


if __name__ == "__main__":
    sys.exit(main())
