"""Check an extraction reply's quotes without labels: the verify-then-trust rule, field by field.

A value is accepted without review only when its evidence is a verbatim quote of the document (whitespace aside, 4
to 200 characters) that carries the value: `groundex.rewards._quoted_verbatim` and `_value_in_evidence`, the check
registered as 20261210-verify-then-trust (results/EXPERIMENTS.md). Every other answered field goes to review, with the
reason; a null is reported as not answered. No labels are used, and nothing here calls a model.

What "carries the value" means is code's best check, with known gaps: a string value must appear in the quote; a
number must appear in it by magnitude (the sign is not compared, so 4.0 passes on "-$4.00"); a date must appear in
one of its written forms (day and month order is not checked); an enum value only has to be one of the field's
options. A passing check is not proof: on the 22 real documents the rule accepted 7 of groundex's 9 wrong values
(results/verify_then_trust.json).

    python -m groundex.quote_check --document doc.md --fields fields.txt --reply reply.json

Fields: one per line, `name (type): description`, with type string, number, integer, date or enum[a|b|c] (the live
demo's format). Reply: one JSON object mapping each field to {"value": ..., "evidence": "..."} or null (groundex's
reply format; a bare value without evidence is answered but can never be accepted).

The results explorer runs this module in the browser (Pyodide), loaded from this repository.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from .core import MAX_EVIDENCE_CHARS
from .rewards import MIN_EVIDENCE_CHARS, _quoted_verbatim, _value_in_evidence
from .score import compact_map, parse_reply, read_prediction, squash_map

TYPES = ("string", "number", "integer", "date")
_LINE = re.compile(r"^([A-Za-z][A-Za-z0-9_]*)\s*\(([^)]*)\)\s*:\s*(.+)$")


def parse_fields(text: str) -> list[dict[str, Any]]:
    """`name (type): description` lines -> field dicts (name, type, description, options for enums)."""
    fields: list[dict[str, Any]] = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("-").strip()
        if not line:
            continue
        m = _LINE.match(line)
        if not m:
            raise ValueError(f"could not read this field line: {line!r} (use: name (type): description)")
        name, kind, desc = m.group(1), m.group(2).strip(), m.group(3).strip()
        if kind.startswith("enum"):
            opts = [o.strip() for o in re.split(r"[|,]", kind[4:].strip("[]: ")) if o.strip()]
            fields.append({"name": name, "type": "enum", "options": opts, "description": desc})
        elif kind in TYPES:
            fields.append({"name": name, "type": kind, "description": desc})
        else:
            raise ValueError(f"unknown type {kind!r} in: {line!r}")
    if not fields:
        raise ValueError("list at least one field")
    return fields


def _quote_problem(evidence: Any, compact_doc: str) -> str:
    """Why `_quoted_verbatim` rejects the evidence ("" when it accepts it), step by step in the same order."""
    if not isinstance(evidence, str):
        return "no quote"
    squashed = squash_map(evidence)[0]
    if len(squashed.replace(" ", "")) < MIN_EVIDENCE_CHARS:
        return f"quote shorter than {MIN_EVIDENCE_CHARS} characters"
    if len(squashed) > MAX_EVIDENCE_CHARS:
        return f"quote longer than {MAX_EVIDENCE_CHARS} characters"
    if compact_map(evidence)[0] not in compact_doc:
        return "quote not found in the document"
    return ""


def _span(evidence: Any, compact_doc: str, idx: list[int]) -> list[int] | None:
    """[start, end) of the first verbatim occurrence of the evidence in the original document, whitespace aside."""
    if not isinstance(evidence, str):
        return None
    ev = compact_map(evidence)[0]
    if not ev:
        return None
    pos = compact_doc.find(ev)
    if pos == -1:
        return None
    return [idx[pos], idx[pos + len(ev) - 1] + 1]


def check(document: str, fields: list[dict[str, Any]], reply: str) -> dict[str, Any]:
    """Per-field verdicts for one reply: accepted (verbatim quote that carries the value), review, or null."""
    obj = parse_reply(reply)
    if obj is None:
        return {"parsed": False, "fields": [], "summary": {"answered": 0, "accepted": 0, "review": 0, "null": 0}}
    compact_doc, idx = compact_map(document)
    rows = []
    for f in fields:
        value, evidence = read_prediction(obj, f["name"])
        row: dict[str, Any] = {"name": f["name"], "type": f["type"], "value": value, "evidence": evidence}
        if value is None:
            row.update(status="null", reason="not answered", quote_found=None, value_in_quote=None, span=None)
        else:
            found = _quoted_verbatim(evidence, compact_doc)
            problem = _quote_problem(evidence, compact_doc)
            assert found == (problem == ""), (f["name"], problem)  # the reasons follow the registered check exactly
            carries = isinstance(evidence, str) and _value_in_evidence(f["type"], value, evidence, f.get("options"))
            if found and carries:
                reason = "verbatim quote that carries the value"
            elif found:
                reason = "the quote does not carry the value"
            else:
                reason = problem
            row.update(
                status="accepted" if found and carries else "review",
                reason=reason,
                quote_found=bool(found),
                value_in_quote=bool(carries),
                span=_span(evidence, compact_doc, idx),  # also for a quote that is in the document but too long
            )
        rows.append(row)
    answered = [r for r in rows if r["status"] != "null"]
    names = {f["name"] for f in fields}
    return {
        "parsed": True,
        "fields": rows,
        "extra_keys": sorted(k for k in obj if k not in names),
        "summary": {
            "answered": len(answered),
            "accepted": sum(r["status"] == "accepted" for r in answered),
            "review": sum(r["status"] == "review" for r in answered),
            "null": len(rows) - len(answered),
        },
    }


def check_text(document: str, fields_text: str, reply: str) -> str:
    """JSON in, JSON out, for callers outside Python (the explorer's in-browser tool)."""
    try:
        return json.dumps(check(document, parse_fields(fields_text), reply), ensure_ascii=False)
    except ValueError as e:
        return json.dumps({"error": str(e)})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--document", required=True, help="the document as text (Markdown from a scraper is fine)")
    ap.add_argument("--fields", required=True, help="one field per line: name (type): description")
    ap.add_argument("--reply", required=True, help="the model's reply: one JSON object")
    args = ap.parse_args(argv)
    out = check(
        Path(args.document).read_text(encoding="utf-8"),
        parse_fields(Path(args.fields).read_text(encoding="utf-8")),
        Path(args.reply).read_text(encoding="utf-8"),
    )
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
