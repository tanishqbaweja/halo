"""Build the before/after examples behind the results explorer (built with Lovable): explorer/examples.json.

    python scripts/explorer_examples.py --real-items <items-v2.jsonl> --sroie-items <sroie.jsonl> \
        --seed4-items <eval-s4.jsonl> --out explorer/examples.json

Each example is a document from the evaluation sets with its requested fields, the gold label, and the saved replies
of the base model and groundex (the same reply files the reported numbers come from), each field scored by
groundex.score.score_item. A quote's position in the document is given only when it appears there verbatim, so the
explorer can highlight it; nothing is regenerated or edited.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.score import parse_reply, read_prediction, score_item  # noqa: E402
from groundex.secondary import load_rows  # noqa: E402

RUNS = Path(__file__).resolve().parent.parent / "results" / "runs"
REAL = {
    "base": RUNS / "20261205-eval-real" / "replies-base.jsonl",
    "groundex": RUNS / "20261205-eval-b3-sftv3" / "sftv3" / "replies-real-v2.jsonl",
}
SROIE = {
    "base": RUNS / "20261208-sroie" / "base" / "sroie" / "replies-30c8acedc450.jsonl.gz",
    "groundex": RUNS / "20261208-sroie" / "groundex" / "sroie" / "replies-46975c48adf4.jsonl.gz",
}
SEED4 = {
    "base": RUNS / "20261205-eval-fresh-s4" / "base" / "replies-55533f0b2453.jsonl",
    "groundex": RUNS / "20261205-eval-fresh-s4" / "sftv3" / "replies-55533f0b2453.jsonl",
}
OUTCOME = {
    "correct": "right value, verbatim quote",
    "correct_null": "rightly null (not stated)",
    "bad_evidence": "right value, quote not verbatim or from the wrong place",
    "wrong_value": "wrong value",
    "missed": "null although stated",
    "hallucinated": "value for a field the document does not state",
}


def replies(path: Path) -> dict[str, str]:
    p = path if path.exists() else path.with_name(path.name + ".gz")
    return {r["id"]: r.get("text") or "" for r in load_rows(str(p))}


def span(doc: str, quote: Any) -> list[int] | None:
    if not isinstance(quote, str) or not quote.strip():
        return None
    i = doc.find(quote)
    return [i, i + len(quote)] if i >= 0 else None


def model_side(item: dict[str, Any], text: str) -> dict[str, Any]:
    obj = parse_reply(text)
    scored = {f["name"]: f["outcome"] for f in score_item(item, text)["fields"]}
    out = {}
    for f in item["fields"]:
        value, quote = read_prediction(obj, f["name"])
        out[f["name"]] = {
            "value": value,
            "quote": quote if isinstance(quote, str) else None,
            "quote_span": span(item["document"], quote),
            "outcome": scored[f["name"]],
            "outcome_text": OUTCOME[scored[f["name"]]],
        }
    return {"fields": out, "document_exact": all(v["outcome"] in ("correct", "correct_null") for v in out.values())}


def example(item: dict[str, Any], base: str, gx: str, title: str, source: str, why: str) -> dict[str, Any]:
    fields = []
    for f in item["fields"]:
        g = item["gold"][f["name"]]
        fields.append(
            {
                "name": f["name"],
                "type": f["type"],
                "description": f["description"],
                **({"options": list(f["options"])} if f.get("options") else {}),
                "gold": None if g is None else {"value": g["value"], "quote": g.get("evidence")},
            }
        )
    return {
        "id": item["id"],
        "title": title,
        "family": item.get("family"),
        "source": source,
        "why_shown": why,
        "document": item["document"],
        "fields": fields,
        "base": model_side(item, base),
        "groundex": model_side(item, gx),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--real-items", required=True)
    ap.add_argument("--sroie-items", required=True)
    ap.add_argument("--seed4-items", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    real = {r["id"]: r for r in load_rows(args.real_items)}
    rb, rg = replies(REAL["base"]), replies(REAL["groundex"])
    picks = [
        (
            "real-0006",
            "EPA sample leave and earnings statement",
            "the worked example: the base model misreads two "
            "amounts and quotes one line loosely; groundex gets every field with a verbatim quote",
        ),
        (
            "real-0019",
            "BIA sample leave and earnings statement",
            "six of the base model's quotes are not verbatim and it "
            "fills a field the document does not state; groundex quotes eleven of the twelve stated fields verbatim and "
            "leaves that field empty",
        ),
        (
            "real-0016",
            "VA laboratory report",
            "table rows: the base model's quotes drop the table's cell separators and "
            "it misses the ordering provider; groundex quotes six of the seven stated fields verbatim",
        ),
        (
            "real-0012",
            "Sample quarterly mortgage statement",
            "a short document where both models are close: the base model misses one verbatim quote",
        ),
        (
            "real-0011",
            "FDIC sample credit card statement",
            "a failure: groundex answers interest paid with the interest charged, a field the "
            "document does not state, which the base model leaves empty",
        ),
    ]
    out = []
    for i, title, why in picks:
        it = real[i]
        src = it.get("source_url") or it.get("source") or ""
        out.append(
            example(
                it,
                rb[i],
                rg[i],
                title,
                f"real public specimen document ({src})" if src else "real public specimen document",
                why,
            )
        )
    # a SROIE receipt where the base model reads a two-digit year as 19xx and groundex does not
    sroie = {r["id"]: r for r in load_rows(args.sroie_items)}
    sb, sg = replies(SROIE["base"]), replies(SROIE["groundex"])
    for i, it in sroie.items():
        if re.search(r"\(\d+\)$", i) or len(it["document"]) > 1500:
            continue
        b = {f["name"]: f["outcome"] for f in score_item(it, sb[i])["fields"]}
        g = {f["name"]: f["outcome"] for f in score_item(it, sg[i])["fields"]}
        bv, _ = read_prediction(parse_reply(sb[i]), "date")
        if (
            b.get("date") == "wrong_value"
            and g.get("date") == "correct"
            and isinstance(bv, str)
            and bv.startswith("19")
        ):
            out.append(
                example(
                    it,
                    sb[i],
                    sg[i],
                    "Scanned receipt (SROIE)",
                    "ICDAR 2019 SROIE, mirror Voxel51/scanned_receipts (CC-BY-4.0 as the mirror declares); "
                    "labels by the competition organisers",
                    "the base model reads the receipt's two-digit year as 19xx; groundex does not. groundex's "
                    "address stops before the store name in brackets that the label includes, and both "
                    "copy the scan's misreading of the company name (D.T.Y. for D.I.Y.)",
                )
            )
            break
    # a generated document where the base model fills a field the document does not state
    s4 = {r["id"]: r for r in load_rows(args.seed4_items)}
    gb, gg = replies(SEED4["base"]), replies(SEED4["groundex"])
    for i, it in s4.items():
        if len(it["document"]) > 1800:
            continue
        b = {f["name"]: f["outcome"] for f in score_item(it, gb[i])["fields"]}
        g = {f["name"]: f["outcome"] for f in score_item(it, gg[i])["fields"]}
        if "hallucinated" in b.values() and all(v in ("correct", "correct_null") for v in g.values()):
            out.append(
                example(
                    it,
                    gb[i],
                    gg[i],
                    "Generated document (evaluation seed 4)",
                    "groundex's seeded generator; gold answers from the generator's records",
                    "the base model answers a field the document does not state; groundex leaves it "
                    "empty and gets every field right",
                )
            )
            break
    data = {
        "source": "Generated by groundex/scripts/explorer_examples.py from the evaluation items and the saved "
        "replies behind the reported numbers (results/runs/)",
        "outcomes": OUTCOME,
        "examples": out,
    }
    Path(args.out).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(
        json.dumps(
            [
                {
                    "id": e["id"],
                    "title": e["title"],
                    "base_exact": e["base"]["document_exact"],
                    "groundex_exact": e["groundex"]["document_exact"],
                }
                for e in out
            ]
        )
    )
    print(Path(args.out).stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
