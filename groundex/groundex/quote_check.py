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
    python -m groundex.quote_check --batch replies.jsonl [--items items.jsonl]   # many replies (check_batch)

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
from .prompt import messages
from .rewards import MIN_EVIDENCE_CHARS, _quoted_verbatim, _value_in_evidence
from .score import compact_map, parse_reply, read_prediction, squash_map

TYPES = ("string", "number", "integer", "date")
_NAME = re.compile(r"^([A-Za-z][A-Za-z0-9_]*)\s*\(")


def _split_line(line: str) -> tuple[str, str, str] | None:
    """(name, type, description) of a `name (type): description` line; the type may hold brackets (enum options
    such as `C(1)`), so the closing bracket is found by depth."""
    m = _NAME.match(line)
    if not m:
        return None
    depth, j = 1, m.end()
    while j < len(line) and depth:
        depth += {"(": 1, ")": -1}.get(line[j], 0)
        j += 1
    rest = line[j:].lstrip()
    if depth or not rest.startswith(":"):
        return None
    return m.group(1), line[m.end() : j - 1].strip(), rest[1:].strip()


def parse_fields(text: str) -> list[dict[str, Any]]:
    """`name (type): description` lines -> field dicts (name, type, description, options for enums). Enum options
    are separated by commas (as groundex's prompt writes them) or bars, so an option that holds a comma needs the
    JSON form of the fields."""
    fields: list[dict[str, Any]] = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("-").strip()
        if not line:
            continue
        parts = _split_line(line)
        if not parts or not parts[2]:
            raise ValueError(f"could not read this field line: {line!r} (use: name (type): description)")
        name, kind, desc = parts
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
        "requested_keys_present": sum(1 for n in names if n in obj),
        "extra_keys": sorted(k for k in obj if k not in names),
        "summary": {
            "answered": len(answered),
            "accepted": sum(r["status"] == "accepted" for r in answered),
            "review": sum(r["status"] == "review" for r in answered),
            "null": len(rows) - len(answered),
        },
    }


def route(document: str, fields: list[dict[str, Any]], reply: str) -> tuple[bool, list[str] | None]:
    """The registered cascade's routing (20261211-cascade): (escalated, the fields sent to review). A document goes to
    another model when the reply does not parse (fields None) or any answered field is sent to review."""
    res = check(document, fields, reply)
    if not res["parsed"]:
        return True, None
    review = [f["name"] for f in res["fields"] if f["status"] == "review"]
    return bool(review), review


def merge_flagged(fields: list[dict[str, Any]], reply: str, other: str, review: list[str] | None) -> tuple[str, int]:
    """The field-level cascade for one escalated document: (merged reply, fields taken from the other model). Each
    field under review takes the other model's entry, the rest keep the reply's; a reply that does not parse is
    replaced whole; when the other model's reply does not parse, the reply stays as it is."""
    o = parse_reply(other)
    if o is None:
        return reply, 0
    if review is None:
        return other, len(fields)
    r = parse_reply(reply) or {}
    merged = {f["name"]: (o.get(f["name"]) if f["name"] in review else r.get(f["name"])) for f in fields}
    return json.dumps(merged, ensure_ascii=False), len(review)


def messages_text(document: str, fields_text: str) -> str:
    """groundex's prompt for a document and its field lines, as JSON chat messages (to ask another model)."""
    return json.dumps(messages({"document": document, "fields": parse_fields(fields_text)}), ensure_ascii=False)


def cascade_text(document: str, fields_text: str, reply: str, other: str = "") -> str:
    """JSON in, JSON out, for the showcase: the routing of a reply and, given the other model's reply, the
    field-level and document-level results of the registered cascade, each with its quote check."""
    try:
        fields = parse_fields(fields_text)
    except ValueError as e:
        return json.dumps({"error": str(e)})
    escalated, review = route(document, fields, reply)
    out: dict[str, Any] = {"escalated": escalated, "review_fields": review, "reply_parsed": review is not None}
    if other:
        merged, taken = merge_flagged(fields, reply, other, review) if escalated else (reply, 0)
        whole = other if escalated and parse_reply(other) is not None else reply
        out.update(
            other_parsed=parse_reply(other) is not None,
            fields_from_other=taken,
            field_level={"reply": merged, "check": check(document, fields, merged)},
            document_level={"reply": whole, "check": check(document, fields, whole)},
            other_check=check(document, fields, other),
        )
    return json.dumps(out, ensure_ascii=False)


def check_text(document: str, fields_text: str, reply: str) -> str:
    """JSON in, JSON out, for callers outside Python (the explorer's in-browser tool)."""
    try:
        return json.dumps(check(document, parse_fields(fields_text), reply), ensure_ascii=False)
    except ValueError as e:
        return json.dumps({"error": str(e)})


_FIELDS_MARK = "Fields:\n"
_DOC_MARK = 'Document:\n"""\n'


def prompt_parts(prompt: Any) -> tuple[str, list[dict[str, Any]]] | None:
    """(document, fields) from groundex's prompt: chat messages (the user turn) or the user text itself."""
    if isinstance(prompt, list):
        text = next((m.get("content", "") for m in prompt if isinstance(m, dict) and m.get("role") == "user"), "")
    else:
        text = str(prompt or "")
    if _FIELDS_MARK not in text or _DOC_MARK not in text:
        return None
    field_text = text.split(_FIELDS_MARK, 1)[1].split("\n\n" + _DOC_MARK, 1)[0]
    document = text.split(_DOC_MARK, 1)[1].rsplit('\n"""', 1)[0]
    return document, parse_fields(field_text)


def _fields_of(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, str):
        return parse_fields(value)
    value = list(value)
    if value and all(isinstance(v, str) for v in value):  # `name (type): description` lines as a list
        return parse_fields("\n".join(value))
    return value


def _is_message(value: Any) -> bool:
    """A chat message: a dict with a role and content (a reply object never has a "role" field next to "content")."""
    return isinstance(value, dict) and "role" in value and "content" in value


def _reply_text(value: Any) -> str:
    """The reply text of a completion: plain text, a chat message, a list of messages (Halo's conversational rows:
    the last assistant turn) or a list of text content parts; any other value is taken as the reply object itself,
    so a reply with a field named "content" stays a reply."""
    if isinstance(value, str):
        return value
    if _is_message(value):
        return _reply_text(value["content"])
    if isinstance(value, list) and value and all(_is_message(m) for m in value):
        assistant = [m for m in value if m["role"] == "assistant"] or value
        return _reply_text(assistant[-1]["content"])
    if isinstance(value, list) and value and all(isinstance(m, dict) and m.get("type") == "text" for m in value):
        return "".join(str(m.get("text", "")) for m in value)
    return json.dumps(value, ensure_ascii=False)


def check_batch(rows_text: str, items_text: str = "") -> dict[str, Any]:
    """Check every reply in a JSON-lines file. A line is one of:
    - {"document", "fields" (field dicts or `name (type): description` lines), "reply" (text or object)};
    - a Halo row with groundex's prompt: {"prompt" (chat messages or text), "completion" or "completions" (a list)};
    - an eval reply {"id", "text"}, its document and fields taken from `items_text` lines {"id", "document",
      "fields"} (groundex's eval items)."""
    items, skipped = {}, []
    for n, line in enumerate(items_text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            it = json.loads(line)
        except ValueError as e:
            skipped.append({"items_line": n, "reason": f"not JSON: {str(e)[:120]}"})
            continue
        if isinstance(it, dict) and "id" in it and it.get("document"):
            items[it["id"]] = it
    rows = []
    totals = {"replies": 0, "parsed": 0, "no_requested_keys": 0, "answered": 0, "accepted": 0, "review": 0, "null": 0}
    reasons: dict[str, int] = {}
    for n, line in enumerate(rows_text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if "prompt" in row:
                parts = prompt_parts(row["prompt"])
                if parts is None:
                    raise ValueError("the prompt is not groundex's prompt (no Fields / Document blocks)")
                document, fields = parts
                replies = row.get("completions") or [row.get("completion", "")]
            elif "document" in row:
                document, fields, replies = row["document"], _fields_of(row["fields"]), [row.get("reply", "")]
            elif row.get("id") in items:
                it = items[row["id"]]
                document, fields = it["document"], _fields_of(it["fields"])
                replies = [row.get("text") or row.get("reply") or ""]
            else:
                raise ValueError("no document: give document and fields, a prompt, or an items file with this id")
        except (ValueError, KeyError, TypeError) as e:
            skipped.append({"line": n, "reason": str(e)[:200]})
            continue
        for k, reply in enumerate(replies):
            res = check(document, fields, _reply_text(reply))
            s = res["summary"]
            totals["replies"] += 1
            totals["parsed"] += int(res["parsed"])
            no_keys = res["parsed"] and res["requested_keys_present"] == 0
            totals["no_requested_keys"] += int(no_keys)
            for key in ("answered", "accepted", "review", "null"):
                totals[key] += s[key]
            for f in res["fields"]:
                if f["status"] == "review":
                    reasons[f["reason"]] = reasons.get(f["reason"], 0) + 1
            rows.append(
                {
                    "line": n,
                    "id": row.get("id", ""),
                    "completion": k,
                    "parsed": res["parsed"],
                    "no_requested_keys": no_keys,
                    **s,
                }
            )
    answered = totals["answered"]
    summary = {**totals, "acceptance_rate": round(totals["accepted"] / answered, 4) if answered else None}
    return {"summary": summary, "review_reasons": reasons, "rows": rows, "skipped": skipped}


def check_batch_text(rows_text: str, items_text: str = "") -> str:
    """JSON lines in, JSON out (the explorer's batch check)."""
    return json.dumps(check_batch(rows_text, items_text), ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--document", help="the document as text (Markdown from a scraper is fine)")
    ap.add_argument("--fields", help="one field per line: name (type): description")
    ap.add_argument("--reply", help="the model's reply: one JSON object")
    ap.add_argument("--batch", help="a JSON-lines file of replies (see check_batch) instead of one reply")
    ap.add_argument("--items", default="", help="with --batch: groundex eval items for replies given as {id, text}")
    args = ap.parse_args(argv)
    if args.batch:
        items = Path(args.items).read_text(encoding="utf-8") if args.items else ""
        out = check_batch(Path(args.batch).read_text(encoding="utf-8"), items)
        print(json.dumps({k: out[k] for k in ("summary", "review_reasons", "skipped")}, indent=1, ensure_ascii=False))
        return 0
    if not (args.document and args.fields and args.reply):
        ap.error("give --document, --fields and --reply, or --batch")
    out = check(
        Path(args.document).read_text(encoding="utf-8"),
        parse_fields(Path(args.fields).read_text(encoding="utf-8")),
        Path(args.reply).read_text(encoding="utf-8"),
    )
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
