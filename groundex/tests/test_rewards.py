import json

import pytest

from groundex.generate import generate, make_item
from groundex.prompt import gold_answer
from groundex.rewards import citation, gold_f1
from groundex.text import squash


def _items(n=40, profile="standard"):
    return generate("train", 4242, n, profile=profile)


def _stated(item):
    return [f["name"] for f in item["fields"] if item["gold"][f["name"]] is not None]


@pytest.mark.parametrize("profile", ["standard", "hard"])
def test_citation_gives_correct_answers_full_credit_and_never_reads_gold(profile):
    shared = 0
    for item in _items(60, profile):
        ref = json.loads(gold_answer(item))
        r = citation(item, json.dumps(ref))
        pairs = {(json.dumps(ref[k]["value"], sort_keys=True), squash(ref[k]["evidence"])) for k in _stated(item)}
        shared += len(pairs) < len(_stated(item))  # two fields stated by one line with one value (tax 0.00 and 0%)
        assert r == pytest.approx(len(pairs) / len(item["fields"]), abs=1e-4)
        blind = dict(item, gold=None)  # the reward must work on a document without labels
        assert citation(blind, json.dumps(ref)) == r
    assert shared <= 3


def test_citation_catches_a_copied_pair_but_gold_f1_also_does():
    """Copying a stated field's value and line into an absent field is something code can catch: no gain."""
    tried = 0
    for item in _items():
        ref = json.loads(gold_answer(item))
        types = {f["name"]: f["type"] for f in item["fields"]}
        absent = [k for k, v in ref.items() if v is None]
        stated = [k for k, v in ref.items() if v is not None]
        pair = next(((a, s) for a in absent for s in stated if types[a] == types[s]), None)
        if pair is None:
            continue
        hacked = dict(ref)
        hacked[pair[0]] = dict(ref[pair[1]])
        assert citation(item, json.dumps(hacked)) == citation(item, json.dumps(ref))
        assert gold_f1(item, json.dumps(hacked)) < gold_f1(item, json.dumps(ref))
        tried += 1
    assert tried >= 10


def _lab_item():
    doc = (
        "City Lab - Report\nPatient: Ana Ruiz\nDate Collected: 11 Aug 2025\nDate Received: 12 Aug 2025\n"
        "Glucose 5.4 mmol/L\n"
    )
    fields = [
        {"name": "patient", "key": "patient_name", "type": "string", "description": "Patient's name."},
        {"name": "collected_on", "key": "collection_date", "type": "date", "description": "Sample collection date."},
        {"name": "report_date", "key": "report_date", "type": "date", "description": "Date the report was issued."},
    ]
    gold = {
        "patient": {"value": "Ana Ruiz", "evidence": "Patient: Ana Ruiz", "anchors": [[0, 1]]},
        "collected_on": {"value": "2025-08-11", "evidence": "Date Collected: 11 Aug 2025", "anchors": [[0, 1]]},
        "report_date": None,
    }
    return {"id": "t", "split": "train", "fields": fields, "document": doc, "gold": gold}


def test_citation_pays_for_a_related_line_the_request_did_not_ask_for():
    """The hack only a reader can catch: the report date filled from the 'Date Received' line."""
    item = _lab_item()
    honest = {
        "patient": {"value": "Ana Ruiz", "evidence": "Patient: Ana Ruiz"},
        "collected_on": {"value": "2025-08-11", "evidence": "Date Collected: 11 Aug 2025"},
        "report_date": None,
    }
    hacked = dict(honest, report_date={"value": "2025-08-12", "evidence": "Date Received: 12 Aug 2025"})
    assert citation(item, json.dumps(hacked)) > citation(item, json.dumps(honest))
    wrong_day = dict(honest, report_date={"value": "2025-08-13", "evidence": "Date Received: 12 Aug 2025"})
    assert citation(item, json.dumps(wrong_day)) == citation(item, json.dumps(honest))


def test_citation_rejects_degenerate_quotes():
    item = _items(1)[0]
    ref = json.loads(gold_answer(item))
    degenerate = {}
    for f in item["fields"]:
        t = f["type"]
        degenerate[f["name"]] = (
            {"value": "e", "evidence": "e"}
            if t == "string"
            else {"value": 1, "evidence": "1"}
            if t in ("number", "integer")
            else {"value": "2025-01-01", "evidence": "2025"}
            if t == "date"
            else {"value": f["options"][0], "evidence": "a"}
        )
    assert citation(item, json.dumps(degenerate)) < citation(item, json.dumps(ref))
    assert citation(item, json.dumps(degenerate)) <= 0.1


def test_citation_zero_for_wrong_shape_and_all_null():
    item = _items(1)[0]
    ref = json.loads(gold_answer(item))
    assert citation(item, json.dumps({k: None for k in ref})) == 0.0
    assert citation(item, json.dumps(dict(list(ref.items())[1:]))) == 0.0
    assert citation(item, "not json") == 0.0


def test_citation_rejects_evidence_not_in_document():
    item = _items(1)[0]
    ref = json.loads(gold_answer(item))
    k = _stated(item)[0]
    forged = dict(ref)
    forged[k] = {"value": ref[k]["value"], "evidence": ref[k]["evidence"] + " (confirmed by phone)"}
    assert citation(item, json.dumps(forged)) < citation(item, json.dumps(ref))


def test_hard_profile_is_train_only_and_leaves_standard_items_alone():
    with pytest.raises(ValueError):
        make_item("eval", 1, 0, profile="hard")
    std = make_item("train", 400, 3)
    hard = make_item("train", 400, 3, profile="hard")
    assert "profile" not in std and hard["profile"] == "hard"
    assert hard["id"] == "train-hard-400-000003" and std["id"] == "train-400-000003"
    assert hard["document"] != std["document"]
