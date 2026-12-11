"""The training-row audit (scripts/row_audit.py): the registered draw, and the quote check on a training row's answer
read from its own prompt."""

import importlib.util
import json
from pathlib import Path

from groundex import prompt

_spec = importlib.util.spec_from_file_location(
    "row_audit", Path(__file__).resolve().parent.parent / "scripts" / "row_audit.py"
)
ra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ra)

ITEM = {
    "fields": [
        {"name": "total", "type": "number", "description": "The amount due."},
        {"name": "po_number", "type": "string", "description": "The purchase order number."},
    ],
    "document": "Invoice 7\nTotal due: $1,250.50\n",
}


def _row(answer: dict) -> dict:
    return {"messages": prompt.messages(ITEM) + [{"role": "assistant", "content": json.dumps(answer)}]}


def test_the_draw_is_fixed_and_sorted():
    a, b = ra.sample_indexes(6748), ra.sample_indexes(6748)
    assert a == b == sorted(a) and len(set(a)) == 100 and max(a) < 6748


def test_a_verbatim_answer_passes_and_a_paraphrase_is_sent_to_review():
    good = _row({"total": {"value": 1250.5, "evidence": "Total due: $1,250.50"}, "po_number": None})
    bad = _row({"total": {"value": 1250.5, "evidence": "Total: 1250.50"}, "po_number": None})
    general = {"messages": [{"role": "user", "content": "2+2?"}, {"role": "assistant", "content": "4"}]}
    res = ra.quote_check_rows([good, bad, general])
    assert res["extraction_rows"] == 2 and res["answered_fields"] == 2 and res["accepted_fields"] == 1
    assert res["row_indexes_sent_to_review"] == [1]
