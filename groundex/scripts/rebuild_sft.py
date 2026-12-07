"""Rebuild the published SFT file (data v3, sft/train.jsonl of trebell/groundex-data) byte for byte, and write a
provenance row for each of its 6,748 rows.

    python scripts/rebuild_sft.py --rewrites <dataset>/sources/rewrites-v1-kept.jsonl \
        --general <dataset>/sources/general-answers-ministral-8b-2512.jsonl --out train.jsonl \
        [--provenance provenance.jsonl]

Data v3 = data v2 + the extraction rows of 1,000 "hard" train items + the general rows v2 did not use, shuffled with
the string seed "sft-order|v3". Data v2 = `python -m groundex.sft --items <4,000 train items, seed 100> <the 841 kept
rewrites> --general <the base model's answers> --general-share 0.15 --seed 0`. The generated items come from this
repository's generator (train seed 100: standard profile, byte-identical to generator 0.2.1, which made them; train
seed 500: the hard profile of 0.2.2). The two model-made inputs are published in the dataset's sources/ folder: the
kept Nebius rewrites (their raw replies, with the reason for every rejection, beside them) and the base model's answers
to the general prompts. The published file was written on Windows, so its rows end with CRLF; the rebuild writes the
same bytes. The script prints the SHA-256 of what it wrote; the published file's is EXPECTED.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from groundex.generate import generate  # noqa: E402
from groundex.sft import build, extraction_row  # noqa: E402

EXPECTED = "6871ecaea9646426a99a19cd5f3dc51e1685244bcf0ee9257e1916c79875c708"


def load(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def rebuild(rewrites: list[dict], general: list[dict]) -> tuple[list[dict], dict[str, dict]]:
    """The data v3 rows, and a provenance record per row id."""
    standard = generate("train", 100, 4000)
    hard = generate("train", 500, 1000, profile="hard")
    v2 = build(standard + rewrites, general, 0.15, 0)
    used = {r["id"] for r in v2}
    unused = [g for g in general if g["id"] not in used]
    rows = v2 + [extraction_row(it) for it in hard]
    rows += [{"id": g["id"], "source": g.get("source", "general"), "messages": g["messages"]} for g in unused]
    random.Random("sft-order|v3").shuffle(rows)

    prov: dict[str, dict] = {}
    for it in standard:
        prov[it["id"]] = {
            "kind": "generated",
            "generator": "0.2.1 (standard profile; unchanged in 0.2.2)",
            "split": "train",
            "seed": 100,
            "index": it["index"],
            "family": it["family"],
            "layout": it["skin"],
            "profile": "standard",
            "added_in": "data v1",
        }
    for it in hard:
        prov[it["id"]] = {
            "kind": "generated",
            "generator": it.get("generator", "0.2.2"),
            "split": "train",
            "seed": 500,
            "index": it["index"],
            "family": it["family"],
            "layout": it["skin"],
            "profile": "hard",
            "added_in": "data v3",
        }
    for it in rewrites:
        rw = it.get("rewrite", {})
        prov[it["id"]] = {
            "kind": "rewrite",
            "rewrite_model": rw.get("model"),
            "rewrite_style": rw.get("style"),
            "source_item": rw.get("source_id"),
            "family": it["family"],
            "layout": it["skin"],
            "filter": "kept: every stated value verbatim, no new number (groundex.rewrite.check)",
            "added_in": "data v1",
        }
    for g in general:
        prov[g["id"]] = {
            "kind": "general",
            "source": g.get("source"),
            "answered_by": "ministral-8b-2512 (Mistral API)",
            "added_in": "data v1" if g["id"] in used else "data v3",
        }
    return rows, prov


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rewrites", required=True)
    ap.add_argument("--general", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--provenance", default="")
    args = ap.parse_args()
    rows, prov = rebuild(load(args.rewrites), load(args.general))
    with open(args.out, "wb") as fh:  # the published file was written on Windows: every row ends with CRLF
        for r in rows:
            fh.write((json.dumps(r, ensure_ascii=False) + "\r\n").encode("utf-8"))
    digest = hashlib.sha256(Path(args.out).read_bytes()).hexdigest()
    if args.provenance:
        with open(args.provenance, "w", encoding="utf-8", newline="\n") as fh:
            for r in rows:
                fh.write(json.dumps({"id": r["id"], **prov[r["id"]]}, ensure_ascii=False) + "\n")
    print(json.dumps({"rows": len(rows), "sha256": digest, "matches_published": digest == EXPECTED}))
    return 0 if digest == EXPECTED else 1


if __name__ == "__main__":
    raise SystemExit(main())
