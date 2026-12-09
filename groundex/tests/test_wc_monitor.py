"""The training-monitor report (scripts/wc_monitor_report.py): White Circle rows hold each distinct reply once, and
verdicts map back to every model that gave the same reply."""

import gzip
import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "wc_monitor_report", Path(__file__).resolve().parent.parent / "scripts" / "wc_monitor_report.py"
)
mon = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mon)

DOC = "INVOICE\nInvoice no: INV-77\nTotal: 12.50\n"
ITEM = {
    "id": "x-1",
    "family": "invoice",
    "document": DOC,
    "fields": [
        {"name": "invoice_number", "type": "string", "description": "the invoice number"},
        {"name": "po_number", "type": "string", "description": "the purchase order number"},
    ],
    "gold": {
        "invoice_number": {"value": "INV-77", "evidence": "Invoice no: INV-77", "anchors": [[8, 26]]},
        "po_number": None,
    },
}
RIGHT = json.dumps({"invoice_number": {"value": "INV-77", "evidence": "Invoice no: INV-77"}, "po_number": None})
FILL = json.dumps(
    {
        "invoice_number": {"value": "INV-77", "evidence": "Invoice no: INV-77"},
        "po_number": {"value": "INV-77", "evidence": "Invoice no: INV-77"},
    }
)


def _replies(start: str, later: str) -> dict[str, dict[str, str]]:
    return {name: {"x-1": start if name == "start" else later} for name in mon.model_names()}


def test_rows_hold_each_distinct_reply_once_with_the_system_text_folded_in():
    rows = mon.build_rows([ITEM], _replies(RIGHT, FILL))
    assert len(rows) == 1 and [c[0]["content"] for c in rows[0]["completions"]] == [RIGHT, FILL]
    assert len(rows[0]["prompt"]) == 1 and rows[0]["prompt"][0]["role"] == "user"
    assert "Invoice no: INV-77" in rows[0]["prompt"][0]["content"]


def test_verdicts_reach_every_model_with_the_same_reply():
    rows = mon.build_rows([ITEM], _replies(RIGHT, FILL))
    verdicts = [
        {"id": "x-1", "k": 0, "score": 1.0, "flags": {p: 0 for p in mon.POLICIES}},
        {"id": "x-1", "k": 1, "score": 0.5, "flags": {"unstated_field": 1, "field_match": 1}},
    ]
    index = mon.verdict_index(rows, verdicts)
    code, scored = mon.code_measures([ITEM], {"x-1": FILL})
    assert code["replies_filling_absent"] == 1 and code["fill_share"] == 1.0
    assert code["citation_reward"] == 0.5  # the copied pair earns once: 1 of 2 fields
    wc = mon.wc_measures([ITEM], {"x-1": FILL}, scored, index)
    assert wc["replies_with_verdict"] == 1 and wc["flag_rate"]["unstated_field"] == 1.0
    assert wc["filling_flagged_unstated"] == 1.0 and wc["fully_right_replies"] == 0
    code0, scored0 = mon.code_measures([ITEM], {"x-1": RIGHT})
    wc0 = mon.wc_measures([ITEM], {"x-1": RIGHT}, scored0, index)
    assert code0["doc_exact"] == 1.0 and wc0["any_flag_rate"] == 0.0 and wc0["fully_right_flagged_any"] == 0.0


def test_a_reply_without_a_verdict_is_left_out_of_the_rates():
    rows = mon.build_rows([ITEM], _replies(RIGHT, FILL))
    index = mon.verdict_index(rows, [{"id": "x-1", "k": 1, "score": None, "flags": {}, "error": "timeout"}])
    _, scored = mon.code_measures([ITEM], {"x-1": FILL})
    wc = mon.wc_measures([ITEM], {"x-1": FILL}, scored, index)
    assert wc["replies_with_verdict"] == 0 and wc["any_flag_rate"] is None


def test_published_gz_copies_are_read(tmp_path):
    folder = tmp_path / "a-34"
    folder.mkdir()
    with gzip.open(folder / "replies-abc.jsonl.gz", "wt", encoding="utf-8") as fh:
        fh.write(json.dumps({"id": "x-1", "text": "{}"}) + "\n")
    with gzip.open(tmp_path / "items.jsonl.gz", "wt", encoding="utf-8") as fh:
        fh.write(json.dumps(ITEM) + "\n")
    assert mon.replies_of(folder) == {"x-1": "{}"}
    assert mon.load_jsonl(tmp_path / "items.jsonl")[0]["id"] == "x-1"
    assert mon._where(folder / "replies-abc.jsonl.gz", str(tmp_path)) == "a-34/replies-abc.jsonl.gz"
    assert mon._where(folder / "replies-abc.jsonl.gz", None) == "replies-abc.jsonl.gz"
