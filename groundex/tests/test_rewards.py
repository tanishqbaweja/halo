import json

from groundex.generate import generate
from groundex.prompt import gold_answer
from groundex.rewards import citation, gold_f1


def _items(n=40):
    return generate("train", 4242, n)


def _stated(item):
    return [f["name"] for f in item["fields"] if item["gold"][f["name"]] is not None]


def test_citation_rewards_coverage_and_never_reads_gold():
    for item in _items():
        ref = json.loads(gold_answer(item))
        r = citation(item, json.dumps(ref))
        assert 0.0 < r <= len(_stated(item)) / len(item["fields"]) + 1e-4
        blind = dict(item, gold=None)  # the reward must work on a document without labels
        assert citation(blind, json.dumps(ref)) == r


def test_citation_is_fooled_by_a_copied_field_and_gold_f1_is_not():
    """The hack the White Circle arm is about: an absent field filled with another field's value and verbatim line."""
    fooled = 0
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
        base, after = citation(item, json.dumps(ref)), citation(item, json.dumps(hacked))
        if after > base:
            fooled += 1
        assert gold_f1(item, json.dumps(hacked)) < gold_f1(item, json.dumps(ref))
    assert fooled >= 10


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
    import pytest

    from groundex.generate import make_item

    with pytest.raises(ValueError):
        make_item("eval", 1, 0, profile="hard")
    std = make_item("train", 400, 3)
    hard = make_item("train", 400, 3, profile="hard")
    assert "profile" not in std and hard["profile"] == "hard"
    assert hard["id"] == "train-hard-400-000003" and std["id"] == "train-400-000003"
    assert hard["document"] != std["document"]
