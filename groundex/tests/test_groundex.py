"""Invariants of the generator and the scorer."""

from __future__ import annotations

import gzip
import json

import pytest

from groundex import figures, report
from groundex.core import MAX_EVIDENCE_CHARS
from groundex.dedup import check
from groundex.families import FAMILIES
from groundex.generate import generate, make_item
from groundex.prompt import gold_answer, messages
from groundex.score import evidence_ok, parse_reply, score_item, value_matches


@pytest.fixture(scope="module")
def items():
    return generate("train", 3, 150) + generate("eval", 3, 150)


def test_deterministic():
    assert make_item("eval", 11, 7) == make_item("eval", 11, 7)
    assert make_item("eval", 11, 7) != make_item("eval", 12, 7)


def test_splits_use_disjoint_layouts():
    train = {(i["family"], i["skin"]) for i in generate("train", 5, 300)}
    evals = {(i["family"], i["skin"]) for i in generate("eval", 5, 300)}
    assert train and evals and not train & evals


def test_anchors_point_at_surfaces(items):
    for it in items:
        for g in it["gold"].values():
            if g is None:
                continue
            assert g["anchors"], it["id"]
            for s, e in g["anchors"]:
                assert it["document"][s:e] == g["surface"], it["id"]


def test_gold_evidence_is_valid_and_short(items):
    for it in items:
        for g in it["gold"].values():
            if g is not None:
                assert len(g["evidence"]) <= MAX_EVIDENCE_CHARS or "\n" in g["surface"]
                assert evidence_ok(g["evidence"], it["document"], g["anchors"]), it["id"]


def test_gold_answer_scores_perfectly(items):
    for it in items:
        r = score_item(it, gold_answer(it))
        assert r["exact"] and r["keys_ok"], it["id"]


def test_requested_names_unique_and_known(items):
    for it in items:
        names = [f["name"] for f in it["fields"]]
        assert len(names) == len(set(names))
        fam = next(f for f in FAMILIES if f.name == it["family"])
        for f in it["fields"]:
            assert f["name"] in fam.spec(f["key"]).names


def test_messages_have_fixed_system_prompt(items):
    m = messages(items[0])
    assert m[0]["role"] == "system" and m[1]["role"] == "user" and items[0]["document"] in m[1]["content"]


def test_parse_reply_tolerates_fences():
    assert parse_reply('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_reply('Here you go: {"a": null} hope it helps') == {"a": None}
    assert parse_reply("no json") is None
    assert parse_reply("[1, 2]") is None


@pytest.mark.parametrize(
    "ftype,pred,gold,ok",
    [
        ("number", "1,234.50", 1234.5, True),
        ("number", 1234.5, 1234.5, True),
        ("number", 1234.4, 1234.5, False),
        ("integer", 12.0, 12, True),
        ("integer", "12", 12, True),
        ("date", "2025-03-04", "2025-03-04", True),
        ("date", "March 4, 2025", "2025-03-04", False),
        ("string", "Sharma, Priya", "Priya Sharma", True),
        ("string", "Dr. Priya Raman", "Priya Raman", True),
        ("string", "Priya Raman, MD", "Priya Raman", True),
        ("string", "Northwind Logistics", "Northwind Logistics GmbH", False),
        ("enum", "Card", "card", True),
        ("string", "", "", False),
        ("number", True, 1.0, False),
    ],
)
def test_value_matches(ftype, pred, gold, ok):
    assert value_matches(ftype, pred, gold) is ok


def test_evidence_must_cover_the_stated_place():
    doc = "Qty 12\nUnit price 12.50\nTotal due: 12\nNotes"
    anchors = [[doc.index("Total due: 12") + 11, doc.index("Total due: 12") + 13]]
    assert evidence_ok("Total due: 12", doc, anchors)
    assert evidence_ok("Total  due:\n12", doc, anchors)  # whitespace differences are fine
    assert not evidence_ok("Qty 12", doc, anchors)  # same number, wrong line
    assert not evidence_ok("Total due: twelve", doc, anchors)  # not verbatim
    assert not evidence_ok("x" * (MAX_EVIDENCE_CHARS + 1), doc, anchors)


def test_outcomes(items):
    it = next(i for i in items if any(v is None for v in i["gold"].values()) and len(i["fields"]) > 3)
    gold = json.loads(gold_answer(it))
    null_name = next(k for k, v in gold.items() if v is None)
    present = [k for k, v in gold.items() if v is not None]
    reply = dict(gold)
    reply[null_name] = {"value": "x", "evidence": "x"}
    reply[present[0]] = None
    reply[present[1]] = {"value": gold[present[1]]["value"], "evidence": "not in the document"}
    out = {f["name"]: f["outcome"] for f in score_item(it, json.dumps(reply))["fields"]}
    assert out[null_name] == "hallucinated"
    assert out[present[0]] == "missed"
    assert out[present[1]] == "bad_evidence"


def test_whitespace_never_decides():
    doc = 'Branch;"Hauptstrasse 154\n18496 Hannover"\nIBAN NL47 NIMB 1756 6353 64'
    s = doc.index("Hauptstrasse")
    anchors = [[s, s + len("Hauptstrasse 154\n18496 Hannover")]]
    assert evidence_ok('Branch;\n"Hauptstrasse 154 18496 Hannover"', doc, anchors)  # a line break added
    assert value_matches("string", "NL47NIMB1756635364", "NL47 NIMB 1756 6353 64")
    assert value_matches("string", "900 252 1404", "900 252 1403") is False  # a different character still counts


def test_alternate_statement_is_valid_evidence():
    fam = next(f for f in FAMILIES if f.name == "insurance_claim")
    for it in generate("eval", 31, 120, families=(fam,)):
        for name, g in it["gold"].items():
            if g and g.get("alt_anchors"):
                s, e = g["alt_anchors"][0]
                assert evidence_ok(it["document"][s:e], it["document"], g["anchors"] + g["alt_anchors"])
                assert not evidence_ok(it["document"][s:e], it["document"], g["anchors"])
                return
    raise AssertionError("no item with an alternate statement found")


def test_replies_load_from_gzip_copies(tmp_path):
    """The repository keeps the 4,000-item replies gzip-compressed: report reads .gz files, figures falls back to them."""
    rows = [{"id": "a", "text": "{}"}, {"id": "b", "text": "null"}]
    (tmp_path / "r.jsonl.gz").write_bytes(gzip.compress("".join(json.dumps(r) + "\n" for r in rows).encode()))
    assert report._load(str(tmp_path / "r.jsonl.gz")) == rows
    assert figures._load(tmp_path / "r.jsonl") == rows


def test_dedup_finds_copies_and_reports_rows_without_text():
    """An eval document copied from training is an exact and a near duplicate; a pointer row (no text) is reported."""
    doc = " ".join(f"word{i}" for i in range(40))
    sets = {"eval": [{"document": doc}, {"document": "a different document " * 5}, {"document": None}]}
    e = check([{"document": doc}], sets, 0.8)["eval"]["eval"]
    assert (e["documents"], e["rows_without_text"]) == (2, 1)
    assert (e["exact_duplicates"], e["near_duplicates_at_0.8"]) == (1, 1)
