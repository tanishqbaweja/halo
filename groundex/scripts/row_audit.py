"""The training-row audit (results/EXPERIMENTS.md, 20261211-row-audit): a uniform sample of 100 released training rows
for a reader, and groundex's quote check on the answer of every extraction row.

    python scripts/row_audit.py sample --train <groundex-data>/sft/train.jsonl \
        --out results/runs/20261211-row-audit/sample.jsonl
    python scripts/row_audit.py report --train <groundex-data>/sft/train.jsonl \
        --sample results/runs/20261211-row-audit/sample.jsonl \
        --verdicts results/runs/20261211-row-audit/verdicts.jsonl --out results/row_audit.json

The reader (a Claude sub-agent, not a person) writes one verdict per sampled row: {"index", "verdict": "ok" or
"defect", "kind": 1-6 or null, "reason"}. Kinds: 1 an answered value the document does not support or that is wrong
for the field; 2 a quote not verbatim in the document or without the value; 3 a stated field answered null or an
unstated field answered; 4 a garbled or self-contradicting document, or one with generation or rewriting artefacts;
5 a wrong or poor answer in a general row; 6 other.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from groundex.dedup import document_of  # noqa: E402
from groundex.quote_check import check, parse_fields  # noqa: E402

SEED, N = 7, 100
FIELDS, DOC = "\n\nFields:\n", '\n\nDocument:\n"""\n'
KINDS = {
    1: "an answered value the document does not support or that is wrong for the field",
    2: "a quote not verbatim in the document or without the value",
    3: "a stated field answered null, or an unstated field answered",
    4: "a garbled or self-contradicting document, or generation or rewriting artefacts",
    5: "a wrong or poor answer in a general row",
    6: "other",
}


def jsonl(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def message(row: dict[str, Any], role: str) -> str:
    return next((m["content"] for m in row["messages"] if m["role"] == role), "")


def sample_indexes(n_rows: int) -> list[int]:
    return sorted(int(i) for i in np.random.default_rng(SEED).choice(n_rows, size=N, replace=False))


def quote_check_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """groundex's quote check on the answer of every row whose prompt holds a document."""
    n = parsed = answered = accepted = 0
    reasons: collections.Counter = collections.Counter()
    sent: list[int] = []
    for i, row in enumerate(rows):
        user = message(row, "user")
        if DOC not in user or FIELDS not in user:
            continue
        n += 1
        fields_text = user[user.index(FIELDS) + len(FIELDS) : user.index(DOC)]
        res = check(document_of(row), parse_fields(fields_text), message(row, "assistant"))
        if not res["parsed"]:
            sent.append(i)
            reasons["the answer does not parse"] += 1
            continue
        parsed += 1
        answered += res["summary"]["answered"]
        accepted += res["summary"]["accepted"]
        review = [f for f in res["fields"] if f["status"] == "review"]
        reasons.update(f["reason"] for f in review)
        if review:
            sent.append(i)
    return {
        "extraction_rows": n,
        "answers_parsed": parsed,
        "answered_fields": answered,
        "accepted_fields": accepted,
        "fields_sent_to_review": answered - accepted,
        "review_reasons": dict(reasons.most_common()),
        "rows_with_a_field_sent_to_review": len(sent),
        "row_indexes_sent_to_review": sent[:200],
    }


def cmd_sample(a: argparse.Namespace) -> int:
    rows = jsonl(a.train)
    idx = sample_indexes(len(rows))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        for i in idx:
            fh.write(json.dumps({"index": i, "messages": rows[i]["messages"]}, ensure_ascii=False) + "\n")
    print(f"{len(idx)} of {len(rows)} rows -> {a.out}")
    return 0


def cmd_report(a: argparse.Namespace) -> int:
    rows = jsonl(a.train)
    sample = jsonl(a.sample)
    if [s["index"] for s in sample] != sample_indexes(len(rows)):
        raise SystemExit("the sample is not the registered draw")
    verdicts = {v["index"]: v for v in jsonl(a.verdicts)}
    if sorted(verdicts) != [s["index"] for s in sample]:
        raise SystemExit("the verdicts do not cover exactly the sampled rows")
    general = {s["index"] for s in sample if DOC not in message(s, "user")}
    defects = [v for v in verdicts.values() if v["verdict"] == "defect"]
    out = {
        "what": "100 released training rows read for defects by a Claude sub-agent (not a person), and groundex's "
        "quote check on the answer of every extraction row (20261211-row-audit)",
        "training_rows": len(rows),
        "sample": {"seed": SEED, "rows": N, "extraction_rows": N - len(general), "general_rows": len(general)},
        "kinds": KINDS,
        "reading": {
            "ok": sum(v["verdict"] == "ok" for v in verdicts.values()),
            "defects": len(defects),
            "defects_by_kind": dict(collections.Counter(int(v["kind"]) for v in defects)),
            "defect_rows": [{"index": v["index"], "kind": int(v["kind"]), "reason": v["reason"]} for v in defects],
        },
        "quote_check_all_extraction_rows": quote_check_rows(rows),
    }
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("sample", "reading")})[:1500])
    print(json.dumps(out["quote_check_all_extraction_rows"])[:800])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample")
    s.add_argument("--train", required=True)
    s.add_argument("--out", required=True)
    r = sub.add_parser("report")
    r.add_argument("--train", required=True)
    r.add_argument("--sample", required=True)
    r.add_argument("--verdicts", required=True)
    r.add_argument("--out", required=True)
    a = ap.parse_args()
    return cmd_sample(a) if a.cmd == "sample" else cmd_report(a)


if __name__ == "__main__":
    raise SystemExit(main())
