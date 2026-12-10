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
from groundex.quote_check import check, check_text, parse_fields  # noqa: E402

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
    """On saved groundex replies (seed 4), every answered field is accepted exactly when 20261210-verify-then-trust
    accepted it."""
    items = {it["id"]: it for it in generate("eval", 4, 40)}
    path = ROOT / "results/runs/20261205-eval-fresh-s4/sftv3/replies-55533f0b2453.jsonl"
    replies = {r["id"]: r["text"] for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if r}
    compared = 0
    for iid, it in items.items():
        ref = {name: acc for name, acc, _right in named_checks(it, replies[iid])}
        got = {
            r["name"]: r["status"] == "accepted" for r in check(it["document"], it["fields"], replies[iid])["fields"]
        }
        got = {k: v for k, v in got.items() if k in ref}
        assert got == ref, iid
        compared += len(ref)
    assert compared > 200
