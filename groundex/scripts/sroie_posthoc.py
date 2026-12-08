"""Post-hoc checks of the SROIE results (found after the registered results; the registered numbers stay as reported).

    python scripts/sroie_posthoc.py --items <sroie.jsonl> --run base=<replies> --run groundex=<replies> \
        --run nuextract=<replies> --out results/sroie_posthoc.json

1. Distinct receipts. The mirror's 712 items hold 626 distinct receipts: 86 items are copies of 61 receipts (ids ending
   in "(n)", with the same OCR text and labels). This rescores the 626 originals, so no receipt counts twice in the
   rates, the paired document bootstrap (10,000 resamples, numpy seed 7) or the exact McNemar tests.
2. Every place the label stands. The registered evidence check uses one anchor per field, the first place the label's
   text appears; a total quoted from a later TOTAL line therefore fails. This rescores the evidence check against every
   place the label's text appears (same matching: any run of spaces, commas and line breaks between its words), on the
   registered 712 items and on the 626 distinct receipts, per field.
The scorer is groundex.score; nothing else changes.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.score import score_item  # noqa: E402
from groundex.secondary import compare, load_rows, score_run, summarise  # noqa: E402

COPY = re.compile(r"\(\d+\)$")
KEEP = ("strict_f1", "strict_doc_exact", "value_f1", "value_doc_exact", "documents")


def every_place(label: str, text: str) -> list[list[int]]:
    parts = [re.escape(p) for p in re.split(r"[\s,]+", label.strip()) if p]
    if not parts:
        return []
    return [[m.start(), m.end()] for m in re.finditer(r"[\s,]*".join(parts), text, re.I)]


def per_field_strict(items: dict[str, dict], path: str, ids: list[str]) -> dict[str, float]:
    replies = {r["id"]: r.get("text") or "" for r in load_rows(path)}
    acc: dict[str, list[int]] = {}
    for i in ids:
        for f in score_item(items[i], replies[i])["fields"]:
            a = acc.setdefault(f["name"], [0, 0])
            a[0] += 1
            a[1] += int(f["strict_ok"])
    return {k: round(r / n, 4) for k, (n, r) in acc.items()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--run", action="append", required=True, help="name=replies (base, groundex, nuextract)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = load_rows(args.items)
    items = {r["id"]: r for r in rows}
    all_ids = [r["id"] for r in rows]
    distinct = [i for i in all_ids if not COPY.search(i)]
    runs = dict(x.split("=", 1) for x in args.run)
    rng = np.random.default_rng(7)

    scored = {n: score_run(items, p, distinct) for n, p in runs.items()}
    models = {n: {k: summarise(m)[k] for k in KEEP} for n, m in scored.items()}
    for n in models:
        if n == "nuextract":  # values only: it gives no evidence
            models[n] = {k: v for k, v in models[n].items() if not k.startswith("strict")}
    diffs = compare(scored, [("groundex", "base"), ("groundex", "nuextract")], rng)
    for k, d in diffs.items():
        drop = ("tolerant", "hallucination") + (("strict",) if "nuextract" in k else ())
        diffs[k] = {m: v for m, v in d.items() if not any(m.startswith(x) or x in m for x in drop)}

    # the evidence check against every place the label stands
    wide = copy.deepcopy(items)
    for it in wide.values():
        for g in it["gold"].values():
            g["anchors"] = every_place(g["surface"], it["document"])
    every = {
        view: {n: per_field_strict(wide, runs[n], ids) for n in ("base", "groundex")}
        for view, ids in (("712 items", all_ids), ("626 distinct receipts", distinct))
    }
    first = {n: per_field_strict(items, runs[n], all_ids) for n in ("base", "groundex")}
    out = {
        "what": "post-hoc checks of the SROIE results (20261208-sroie-posthoc); the registered results are results/sroie.json "
        "and results/nuextract.json",
        "items_sha256": hashlib.sha256(Path(args.items).read_bytes()).hexdigest(),
        "items": len(all_ids),
        "distinct_receipts": len(distinct),
        "copies": len(all_ids) - len(distinct),
        "receipts_with_copies": len({COPY.sub("", i) for i in all_ids if COPY.search(i)}),
        "distinct": {"models": models, "differences": diffs},
        "evidence_right_per_field": {"first place only (registered)": {"712 items": first}, "every place": every},
        "replies": {n: Path(p).name for n, p in runs.items()},
    }
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"distinct": models, "every_place_712": every["712 items"]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
