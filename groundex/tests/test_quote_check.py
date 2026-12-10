"""groundex.quote_check: the verify-then-trust rule per field, as the explorer's in-browser tool runs it."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from verify_then_trust import named_checks  # noqa: E402

from groundex.generate import generate  # noqa: E402
from groundex.prompt import messages  # noqa: E402
from groundex.quote_check import check, check_batch, check_text, parse_fields  # noqa: E402

DOC = "ACME SUPPLY CO.\nInvoice No:   INV-1001\nIssued March 5, 2024\n| Item | Qty | Amount |\n| Bolts | 4 | 1,234.50 |\n"
FIELDS = """invoice_number (string): The invoice number.
issue_date (date): Date the invoice was issued.
total (number): Amount of the bolts line.
po_number (string): Purchase order number.
status (enum[paid|unpaid]): Payment status."""


def test_parse_fields_formats():
    fs = parse_fields(FIELDS + "\nkind (enum: a, b): either")
    assert [f["type"] for f in fs] == ["string", "date", "number", "string", "enum", "enum"]
    assert fs[4]["options"] == ["paid", "unpaid"] and fs[5]["options"] == ["a", "b"]
    with pytest.raises(ValueError):
        parse_fields("total: no type")
    with pytest.raises(ValueError):
        parse_fields("total (money): unknown type")


def test_accept_review_and_null():
    reply = {
        "invoice_number": {
            "value": "INV-1001",
            "evidence": "Invoice No: INV-1001",
        },  # whitespace differs: still verbatim
        "issue_date": {"value": "2024-03-05", "evidence": "Issued March 5, 2024"},
        "total": {"value": 1234.5, "evidence": "Total: 1,234.50"},  # not in the document
        "po_number": None,
        "status": {"value": "paid", "evidence": "ACME SUPPLY CO."},  # verbatim, but carries no option of the enum
    }
    out = check(DOC, parse_fields(FIELDS), json.dumps(reply))
    by = {r["name"]: r for r in out["fields"]}
    assert by["invoice_number"]["status"] == "accepted"
    start, end = by["invoice_number"]["span"]
    assert DOC[start:end] == "Invoice No:   INV-1001"
    assert by["issue_date"]["status"] == "accepted"
    assert by["total"]["status"] == "review" and by["total"]["quote_found"] is False and by["total"]["span"] is None
    assert by["po_number"]["status"] == "null"
    # for an enum the registered rule checks only that the quote is verbatim and the value is one of the options
    assert by["status"]["quote_found"] is True and by["status"]["status"] == "accepted"
    assert out["summary"] == {"answered": 4, "accepted": 3, "review": 1, "null": 1}


def test_unparseable_and_errors():
    assert check(DOC, parse_fields(FIELDS), "not json")["parsed"] is False
    assert "error" in json.loads(check_text(DOC, "bad line", "{}"))


def test_same_decisions_as_the_registered_check():
    """On saved replies of both models (seed 4), the same fields count as answered and every answered field is
    accepted exactly when 20261210-verify-then-trust accepted it."""
    items = {it["id"]: it for it in generate("eval", 4, 60)}
    runs = ROOT / "results/runs/20261205-eval-fresh-s4"
    compared = 0
    for path in (runs / "sftv3/replies-55533f0b2453.jsonl", runs / "base/replies-55533f0b2453.jsonl"):
        replies = {r["id"]: r["text"] for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if r}
        for iid, it in items.items():
            ref = {name: acc for name, acc, _right in named_checks(it, replies[iid])}
            rows = check(it["document"], it["fields"], replies[iid])["fields"]
            got = {r["name"]: r["status"] == "accepted" for r in rows if r["status"] != "null"}
            assert got == ref, (path.parent.name, iid)
            compared += len(ref)
    assert compared > 600


def test_reasons():
    doc = "Name: Ann Lee\nTotal: $4.00\n" + "x" * 300
    fields = parse_fields("name (string): The name.\ntotal (number): The total.\nlong (string): A long one.")
    reply = {
        "name": {"value": "Ann Lee", "evidence": "Nam"},  # too short
        "total": {"value": 9.0, "evidence": "Total: $4.00"},  # verbatim, does not carry 9.0
        "long": {"value": "x", "evidence": "x" * 250},  # verbatim but over 200 characters
    }
    by = {r["name"]: r for r in check(doc, fields, json.dumps(reply))["fields"]}
    assert by["name"]["reason"].startswith("quote shorter than")
    assert by["total"]["reason"] == "the quote does not carry the value" and by["total"]["span"] is not None
    assert by["long"]["reason"] == "quote longer than 200 characters" and by["long"]["span"] is not None


def test_batch_formats_agree_with_single_checks():
    """The three line formats of check_batch give the same verdicts as check() reply by reply; bad lines are skipped."""
    items = generate("eval", 4, 5)
    path = ROOT / "results/runs/20261205-eval-fresh-s4/sftv3/replies-55533f0b2453.jsonl"
    replies = {r["id"]: r["text"] for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if r}
    halo_rows = [{"prompt": messages(it), "completions": [replies[it["id"]], "not json"]} for it in items]
    plain_rows = [{"document": it["document"], "fields": it["fields"], "reply": replies[it["id"]]} for it in items]
    id_rows = [{"id": it["id"], "text": replies[it["id"]]} for it in items]
    items_text = "\n".join(json.dumps(it) for it in items)
    expected = sum(check(it["document"], it["fields"], replies[it["id"]])["summary"]["accepted"] for it in items)
    a = check_batch("\n".join(json.dumps(r) for r in halo_rows) + "\n{bad line")
    b = check_batch("\n".join(json.dumps(r) for r in plain_rows))
    c = check_batch("\n".join(json.dumps(r) for r in id_rows), items_text)
    assert a["summary"]["replies"] == 10 and a["summary"]["parsed"] == 5 and len(a["skipped"]) == 1
    assert a["summary"]["accepted"] == b["summary"]["accepted"] == c["summary"]["accepted"] == expected
    assert b["summary"]["acceptance_rate"] == c["summary"]["acceptance_rate"]
