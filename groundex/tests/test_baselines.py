"""The baseline prompts (few-shot, schema-constrained decoding) and the renamed-field checks."""

from __future__ import annotations

import json

from groundex.generate import generate
from groundex.prompt import few_shot_messages, gold_answer, json_schema, messages
from groundex.rename_fields import usable


def test_few_shot_messages_keep_the_item_last():
    shots = generate("train", 7777, 2)
    item = generate("eval", 41, 1)[0]
    msgs = few_shot_messages(item, shots)
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user", "assistant", "user"]
    assert msgs[-1] == messages(item)[1] and msgs[0] == messages(item)[0]
    assert json.loads(msgs[2]["content"]) == json.loads(gold_answer(shots[0]))


def test_json_schema_has_exactly_the_requested_keys():
    item = generate("eval", 42, 1)[0]
    schema = json_schema(item)
    names = [f["name"] for f in item["fields"]]
    assert schema["required"] == names and list(schema["properties"]) == names
    assert schema["additionalProperties"] is False
    for f in item["fields"]:
        null, pair = schema["properties"][f["name"]]["anyOf"]
        assert null == {"type": "null"} and pair["required"] == ["value", "evidence"]
        if f["type"] == "enum":
            assert pair["properties"]["value"]["enum"] == list(f["options"])


def test_renames_must_be_new_names_and_new_descriptions():
    f = {"name": "invoice_date", "description": "Date the invoice was issued."}
    assert usable(f, {"new_name": "billing_issue_day", "new_description": "The day the bill was issued."})
    assert not usable(f, {"new_name": "invoice_date", "new_description": "Issue date."})
    assert not usable(f, {"new_name": "date_invoice", "new_description": "Issue date."})
    assert not usable(f, {"new_name": "Bad Name", "new_description": "Issue date."})
    assert not usable(f, {"new_name": "issue_day", "new_description": "Date the invoice was issued."})
    assert not usable(f, None)
