"""The post-hoc secondary analyses: markup-tolerant evidence, the three scoring rules, the McNemar test."""

from __future__ import annotations

import json

import numpy as np

from groundex.generate import generate
from groundex.prompt import gold_answer
from groundex.score import aggregate, score_item
from groundex.secondary import RULES, mcnemar, score_doc, strip_map, summarise, tolerant_evidence_ok

DOC = "| Gross Pay: |  | 4,146.40 |\nPart B Deductible: **$147.00**\nName: <u>Ana Ruiz</u>"


def _anchor(text: str) -> list[list[int]]:
    i = DOC.index(text)
    return [[i, i + len(text)]]


def test_strip_map_keeps_indices():
    stripped, idx = strip_map(DOC)
    assert "GrossPay:4,146.40" in stripped
    assert all(DOC[i] == ch for ch, i in zip(stripped, idx, strict=True))


def test_tolerant_evidence_accepts_quotes_without_markup_only():
    stripped = strip_map(DOC)
    assert tolerant_evidence_ok("Gross Pay: 4,146.40", _anchor("4,146.40"), stripped)
    assert tolerant_evidence_ok("Part B Deductible: $147.00", _anchor("$147.00"), stripped)
    assert tolerant_evidence_ok("Name: Ana Ruiz", _anchor("Ana Ruiz"), stripped)
    # the right text from a place that does not state the field still fails
    assert not tolerant_evidence_ok("Gross Pay: 4,146.40", _anchor("$147.00"), stripped)
    # text the document does not contain still fails
    assert not tolerant_evidence_ok("Gross Pay: 4,146.41", _anchor("4,146.40"), stripped)
    assert not tolerant_evidence_ok(None, _anchor("4,146.40"), stripped)


def test_strict_and_value_rules_match_score_aggregate():
    items = generate("eval", 31, 8)
    replies = [gold_answer(it) for it in items[:4]] + [
        json.dumps({f["name"]: None for f in it["fields"]}) for it in items[4:]
    ]
    rows = np.array([score_doc(it, r) for it, r in zip(items, replies, strict=True)])
    mine = summarise(rows)
    ref = aggregate([score_item(it, r) for it, r in zip(items, replies, strict=True)])
    assert abs(mine["strict_f1"] - ref["strict_f1"]) < 1e-3
    assert abs(mine["value_f1"] - ref["value_f1"]) < 1e-3
    assert mine["strict_doc_exact"] == mine["tolerant_doc_exact"] == mine["value_doc_exact"]
    for k in RULES:
        assert rows[:4, 4 * RULES.index(k) + 3].all()


def test_mcnemar_exact():
    a = np.zeros((10, 14), dtype=np.int64)
    b = np.zeros((10, 14), dtype=np.int64)
    a[:7, 3] = 1  # strict exact: the first model alone gets 7 documents fully right
    res = mcnemar(a, b, "strict")
    assert res == {"only_first": 7, "only_second": 0, "p_two_sided": 0.0156}
