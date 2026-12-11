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
from groundex.grpo_rows import _row  # noqa: E402
from groundex.prompt import messages  # noqa: E402
from groundex.quote_check import (
    cascade_text,
    check,
    check_batch,
    check_text,
    merge_flagged,
    messages_text,
    parse_fields,
    route,
)  # noqa: E402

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


def _per_reply(res):
    return [(r["parsed"], r["answered"], r["accepted"], r["review"], r["null"]) for r in res["rows"]]


def test_batch_on_halo_rows_matches_check_reply_by_reply():
    """Rows in Halo's own format (groundex.grpo_rows: completions as lists of chat messages) and a singular
    conversational completion give, reply by reply, the same counts as check()."""
    items = generate("eval", 4, 6)
    path = ROOT / "results/runs/20261205-eval-fresh-s4/base/replies-55533f0b2453.jsonl"
    replies = {r["id"]: r["text"] for r in map(json.loads, path.read_text(encoding="utf-8").splitlines()) if r}
    rows = [_row(it, [replies[it["id"]], "not json"], [0.0, 0.0]) for it in items]
    rows.append(
        {"prompt": messages(items[0]), "completion": [{"role": "assistant", "content": replies[items[0]["id"]]}]}
    )
    res = check_batch("\n".join(json.dumps(r) for r in rows))
    expected = []
    for it in items:
        for text in (replies[it["id"]], "not json"):
            s = check(it["document"], it["fields"], text)
            expected.append(
                (
                    s["parsed"],
                    s["summary"]["answered"],
                    s["summary"]["accepted"],
                    s["summary"]["review"],
                    s["summary"]["null"],
                )
            )
    first = check(items[0]["document"], items[0]["fields"], replies[items[0]["id"]])["summary"]
    expected.append((True, first["answered"], first["accepted"], first["review"], first["null"]))
    assert _per_reply(res) == expected
    assert res["summary"]["answered"] > 0 and res["summary"]["no_requested_keys"] == 0


def test_batch_robustness():
    doc = "Status: C(1)\nTotal: 4.00\n"
    fields_lines = ["kind (enum: C(1), S(2), D): The status code.", "total (number): The total."]
    assert [f["options"] for f in parse_fields("\n".join(fields_lines)) if f["type"] == "enum"] == [
        ["C(1)", "S(2)", "D"]
    ]
    row = {
        "document": doc,
        "fields": fields_lines,
        "reply": {"kind": {"value": "C(1)", "evidence": "Status: C(1)"}, "total": None},
    }
    other = {"document": doc, "fields": fields_lines, "reply": {"something": "else"}}
    res = check_batch(json.dumps(row) + "\n" + json.dumps(other), "not json\n")
    assert res["summary"]["accepted"] == 1 and res["summary"]["no_requested_keys"] == 1
    assert res["skipped"] == [{"items_line": 1, "reason": res["skipped"][0]["reason"]}]


def test_batch_reply_with_a_field_named_content():
    """A reply object whose fields include one named "content" is checked as a reply, not unwrapped as a message."""
    doc = "Content: grain\nWeight: 40 kg\nOrigin: Kansas\n"
    fields = [
        {"name": "content", "type": "string", "description": "What the sack holds."},
        {"name": "weight", "type": "number", "description": "Weight in kg."},
        {"name": "origin", "type": "string", "description": "Where it comes from."},
    ]
    reply = {
        "content": {"value": "grain", "evidence": "Content: grain"},
        "weight": {"value": 40, "evidence": "Weight: 40 kg"},
        "origin": {"value": "Kansas", "evidence": "Origin: Kansas"},
    }
    single = check(doc, fields, json.dumps(reply))["summary"]
    for r in (reply, {**reply, "content": None}, {**reply, "content": "grain"}):
        want = check(doc, fields, json.dumps(r))
        got = check_batch(json.dumps({"document": doc, "fields": fields, "reply": r}))
        assert got["summary"]["parsed"] == int(want["parsed"]) == 1
        assert got["summary"]["answered"] == want["summary"]["answered"]
        assert got["summary"]["accepted"] == want["summary"]["accepted"]
    assert single["accepted"] == 3


def test_cascade_rule_and_page_helpers():
    """The registered cascade (20261211-cascade): route flags a reply with a field sent to review or a reply that does
    not parse; merge_flagged swaps only the flagged fields; the page's JSON helpers agree with both."""
    doc = "Invoice no: 4471\nDate: 3 March 2024\nTotal due: $1,250.50\n"
    lines = "invoice_number (string): The invoice number.\ntotal (number): Amount due.\npo_number (string): Purchase order."
    fields = parse_fields(lines)
    good = {"value": "4471", "evidence": "Invoice no: 4471"}
    g = json.dumps(
        {"invoice_number": good, "total": {"value": 1250.5, "evidence": "Total: 1250.50"}, "po_number": None}
    )
    o = json.dumps(
        {
            "invoice_number": {"value": "9", "evidence": "x"},
            "total": {"value": 1250.5, "evidence": "Total due: $1,250.50"},
        }
    )
    assert route(doc, fields, g) == (True, ["total"])
    assert route(doc, fields, "not json") == (True, None)
    ok = json.dumps({"invoice_number": good, "total": None, "po_number": None})
    assert route(doc, fields, ok) == (False, [])
    merged, taken = merge_flagged(fields, g, o, ["total"])
    assert taken == 1 and json.loads(merged)["invoice_number"] == good and json.loads(merged)["po_number"] is None
    assert merge_flagged(fields, g, "not json", ["total"]) == (g, 0)
    assert merge_flagged(fields, "not json", o, None) == (o, 3)
    r = json.loads(cascade_text(doc, lines, g, o))
    assert r["escalated"] and r["review_fields"] == ["total"] and r["fields_from_other"] == 1
    assert r["field_level"]["check"]["summary"]["accepted"] == 2
    assert r["document_level"]["reply"] == o
    assert json.loads(cascade_text(doc, lines, ok, o))["field_level"]["reply"] == ok
    m = json.loads(messages_text(doc, lines))
    assert [x["role"] for x in m] == ["system", "user"] and m[1]["content"].endswith(doc + '\n"""')
