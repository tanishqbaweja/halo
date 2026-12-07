"""The chat messages a model sees and the answer it should give."""

from __future__ import annotations

import json
from typing import Any

SYSTEM_PROMPT = (
    "You extract information from documents. You answer with one JSON object and nothing else, and you never state "
    "a value the document does not support."
)

_INSTRUCTIONS = """Extract the fields listed below from the document.

Rules:
- Reply with one JSON object whose keys are exactly the listed field names, in the listed order.
- For a field the document states, give {"value": ..., "evidence": "..."}. The value uses the field's format. The evidence is the shortest passage of the document that states the value (one line or sentence), copied character for character.
- For a field the document does not state, give null. Do not guess or infer it from other fields.
- Formats: date = a string "YYYY-MM-DD"; number and integer = a JSON number without currency symbols, units or thousands separators; enum = exactly one of the listed options, as a string; string = the text as the document writes it.

Example of the reply's shape (not about this document):
{"invoice_date": {"value": "2024-03-01", "evidence": "Date: 1 March 2024"}, "total": {"value": 1250.5, "evidence": "Total due: $1,250.50"}, "po_number": null}"""


def field_line(f: dict[str, Any]) -> str:
    kind = f"enum: {', '.join(f['options'])}" if f["type"] == "enum" else f["type"]
    return f"- {f['name']} ({kind}): {f['description']}"


def user_message(fields: list[dict[str, Any]], document: str) -> str:
    lines = "\n".join(field_line(f) for f in fields)
    return f'{_INSTRUCTIONS}\n\nFields:\n{lines}\n\nDocument:\n"""\n{document}\n"""'


def messages(item: dict[str, Any]) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message(item["fields"], item["document"])},
    ]


def gold_answer(item: dict[str, Any]) -> str:
    """The reference reply: one compact JSON line, keys in request order."""
    out: dict[str, Any] = {}
    for f in item["fields"]:
        g = item["gold"][f["name"]]
        out[f["name"]] = None if g is None else {"value": g["value"], "evidence": g["evidence"]}
    return json.dumps(out, ensure_ascii=False)


def few_shot_messages(item: dict[str, Any], examples: list[dict[str, Any]]) -> list[dict[str, str]]:
    """The same system turn, then each example as a user turn and its reference reply, then the item (baselines only)."""
    out = [{"role": "system", "content": SYSTEM_PROMPT}]
    for ex in examples:
        out.append({"role": "user", "content": user_message(ex["fields"], ex["document"])})
        out.append({"role": "assistant", "content": gold_answer(ex)})
    out.append({"role": "user", "content": user_message(item["fields"], item["document"])})
    return out


_VALUE_SCHEMA = {"date": {"type": "string"}, "number": {"type": "number"}, "integer": {"type": "integer"}}


def json_schema(item: dict[str, Any]) -> dict[str, Any]:
    """A JSON Schema of the reply for schema-constrained decoding (a baseline): exactly the requested keys, each null or
    {"value", "evidence"} with the field's value type."""
    props: dict[str, Any] = {}
    for f in item["fields"]:
        if f["type"] == "enum":
            value: dict[str, Any] = {"type": "string", "enum": list(f["options"])}
        else:
            value = _VALUE_SCHEMA.get(f["type"], {"type": "string"})
        pair = {
            "type": "object",
            "properties": {"value": value, "evidence": {"type": "string"}},
            "required": ["value", "evidence"],
            "additionalProperties": False,
        }
        props[f["name"]] = {"anyOf": [{"type": "null"}, pair]}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
