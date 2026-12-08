"""Build the SROIE eval items (a benchmark labelled by a third party) from the Hugging Face mirror of ICDAR 2019 SROIE.

    python scripts/build_sroie.py --out <dir>/sroie.jsonl [--samples <samples.json>]

Without --samples it downloads samples.json from the mirror Voxel51/scanned_receipts (CC-BY-4.0, as the mirror
declares) at a pinned revision. One item per receipt, in the eval's format:
- document: the mirror's OCR transcripts, one per line, in its order;
- fields: SROIE's four (company, address, date, total) with descriptions fixed before any model was scored;
- gold: the organisers' labels; the date read day-first into YYYY-MM-DD (two-digit years are 20YY), the total as a
  number; a label that is empty or does not parse drops that field from that receipt;
- anchors: where the label stands in the text, any run of spaces, commas and line breaks allowed between its words;
  a field whose label is not found keeps its value but has no anchor (its evidence check cannot pass).
Prints the counts of dropped fields and of fields without an anchor, and the SHA-256 of the written file.
The mirror holds 712 receipt images: 626 distinct receipts (SROIE's training split) and 86 copies of 61 of them (ids
ending in "(n)", same text and labels). All 712 are kept, as the check was registered; scripts/sroie_posthoc.py
rescores the 626.
Run it with `python -I` when samples.json comes from elsewhere: it only reads JSON.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import urllib.request
from pathlib import Path

MIRROR = "Voxel51/scanned_receipts"
REVISION = "3ddf1beda2f4d1cd56efa11503c0ab87edb2de80"
URL = f"https://huggingface.co/datasets/{MIRROR}/resolve/{REVISION}/samples.json"
FIELDS = [
    {"name": "company", "type": "string", "description": "Name of the company or shop that issued the receipt."},
    {"name": "address", "type": "string", "description": "Address of that company or shop as printed on the receipt."},
    {"name": "date", "type": "date", "description": "Date of the receipt."},
    {"name": "total", "type": "number", "description": "Total amount of the receipt (the final amount to pay)."},
]
MONTHS = {
    m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)
}


def _year(y: str) -> int:
    return 2000 + int(y) if len(y) == 2 else int(y)


def parse_date(label: str) -> str | None:
    """Day-first reading of a receipt date label, as YYYY-MM-DD; None if it does not parse."""
    s = label.strip()
    pats = [
        (r"(\d{1,2})[/\-. ](\d{1,2})[/\-. ](\d{2}|\d{4})", lambda m: (_year(m[3]), int(m[2]), int(m[1]))),
        (r"(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})", lambda m: (int(m[1]), int(m[2]), int(m[3]))),
        (
            r"(\d{1,2})(?:st|nd|rd|th)?[\s\-/.]*([A-Za-z]{3,9})[\s\-/.,]*(\d{2}|\d{4})",
            lambda m: (_year(m[3]), MONTHS.get(m[2][:3].lower(), 0), int(m[1])),
        ),
        (
            r"([A-Za-z]{3,9})[\s\-/.]*(\d{1,2})(?:st|nd|rd|th)?[\s\-/.,]*(\d{2}|\d{4})",
            lambda m: (_year(m[3]), MONTHS.get(m[1][:3].lower(), 0), int(m[2])),
        ),
    ]
    for pat, ymd in pats:
        m = re.fullmatch(pat, s)
        if m:
            try:
                return dt.date(*ymd(m)).isoformat()
            except ValueError:
                return None
    return None


def parse_total(label: str) -> float | None:
    s = re.sub(r"[^0-9.,\-]", "", label.strip()).replace(",", "")
    try:
        return float(s) if s and s.count(".") <= 1 else None
    except ValueError:
        return None


def find_anchor(label: str, text: str) -> tuple[int, int] | None:
    parts = [re.escape(p) for p in re.split(r"[\s,]+", label.strip()) if p]
    if not parts:
        return None
    m = re.search(r"[\s,]*".join(parts), text, re.I)
    return (m.start(), m.end()) if m else None


def build(samples: list[dict]) -> tuple[list[dict], dict[str, int]]:
    items, counts = [], {"dropped": 0, "no_anchor": 0}
    for i, s in enumerate(sorted(samples, key=lambda x: x["filepath"])):
        text = "\n".join(d["label"] for d in s["text_detections"]["detections"])
        rid = Path(s["filepath"]).stem
        fields, gold = [], {}
        for f in FIELDS:
            label = (s.get(f["name"]) or "").strip()
            value = {"string": lambda x: x or None, "date": parse_date, "number": parse_total}[f["type"]](label)
            if value is None:
                counts["dropped"] += 1
                continue
            span = find_anchor(label, text)
            counts["no_anchor"] += span is None
            fields.append({**f, "key": f["name"]})
            gold[f["name"]] = {
                "value": value,
                "surface": label,
                "anchors": [list(span)] if span else [],
                "evidence": text[span[0] : span[1]] if span else label,
            }
        items.append(
            {
                "id": f"sroie-{rid}",
                "split": "eval",
                "seed": None,
                "index": i,
                "generator": "sroie",
                "family": "receipt",
                "skin": "sroie",
                "noise": {},
                "source_url": f"https://huggingface.co/datasets/{MIRROR}/blob/{REVISION}/{s['filepath']}",
                "fields": fields,
                "document": text,
                "gold": gold,
            }
        )
    return items, counts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", default="", help="a local copy of the mirror's samples.json (default: download it)")
    args = ap.parse_args()
    if args.samples:
        raw = Path(args.samples).read_bytes()
    else:
        with urllib.request.urlopen(URL, timeout=300) as r:
            raw = r.read()
    items, counts = build(json.loads(raw)["samples"])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    data = "".join(json.dumps(it, ensure_ascii=False) + "\n" for it in items).encode("utf-8")
    out.write_bytes(data)
    n_fields = sum(len(it["fields"]) for it in items)
    print(
        json.dumps(
            {
                "items": len(items),
                "fields": n_fields,
                "fields_dropped": counts["dropped"],
                "fields_without_anchor": counts["no_anchor"],
                "samples_sha256": hashlib.sha256(raw).hexdigest(),
                "items_sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
