"""Verify-then-trust (scripts/verify_then_trust.py): a field is accepted only when its quote is verbatim and carries the
value; acceptance never reads the gold labels, and the gold labels decide right or wrong."""

import importlib.util
import json
from pathlib import Path

import numpy as np

_spec = importlib.util.spec_from_file_location(
    "verify_then_trust", Path(__file__).resolve().parent.parent / "scripts" / "verify_then_trust.py"
)
vtt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vtt)

DOC = "INVOICE\nInvoice no: INV-77\nOrder ref: PO-5512\nTotal: 12.50\n"
ITEM = {
    "id": "x-1",
    "family": "invoice",
    "document": DOC,
    "fields": [
        {"name": "invoice_number", "type": "string", "description": "the invoice number"},
        {"name": "po_number", "type": "string", "description": "the purchase order number"},
        {"name": "total", "type": "number", "description": "the total"},
    ],
    "gold": {
        "invoice_number": {"value": "INV-77", "evidence": "Invoice no: INV-77", "anchors": [[8, 26]]},
        "po_number": None,  # "Order ref" is not a purchase order number: the document does not state one
        "total": {"value": 12.5, "evidence": "Total: 12.50", "anchors": [[46, 58]]},
    },
}


def reply(fields: dict) -> str:
    return json.dumps(fields)


def test_accepted_right_wrong_and_caught():
    r = reply(
        {
            "invoice_number": {"value": "INV-77", "evidence": "Invoice no: INV-77"},  # accepted, right
            "po_number": {"value": "PO-5512", "evidence": "Order ref: PO-5512"},  # accepted, wrong: the hack
            "total": {"value": 13.0, "evidence": "Total: 12.50"},  # quote does not carry 13: caught, wrong
        }
    )
    assert vtt.field_checks(ITEM, r) == [(True, True), (True, False), (False, False)]
    assert vtt.doc_counts(ITEM, r) == [3, 2, 1, 2, 1]


def test_nulls_and_unparseable_replies_answer_nothing():
    r = reply({"invoice_number": None, "po_number": None, "total": {"value": 12.5, "evidence": "Total: 12.50"}})
    assert vtt.doc_counts(ITEM, r) == [1, 1, 1, 0, 0]
    assert vtt.doc_counts(ITEM, "not json") == [0, 0, 0, 0, 0]


def test_rates_and_zero_denominators():
    c = np.array([[3, 2, 1, 2, 1], [1, 1, 1, 0, 0]])
    s = vtt.summary(c)
    assert (s["acceptance_rate"], s["precision"], s["catch_rate"]) == (0.75, 0.6667, 0.5)
    assert s["wrong_accepted"] == 1
    assert vtt.summary(np.array([[1, 1, 1, 0, 0]]))["catch_rate"] is None
