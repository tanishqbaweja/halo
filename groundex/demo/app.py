"""groundex demo: paste a document, list the fields you want, and get one JSON object back in which every value carries
a verbatim quote of where the document states it (or null when it does not).

Runs trebell/ministral3-8b-groundex with vLLM on one GPU, with the same prompt and greedy settings as the evaluation
(groundex/scripts/eval.sh). The Space sleeps when idle: the first request after a pause waits for the model to load.
"""

from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path

import gradio as gr

MODEL = os.environ.get("GROUNDEX_MODEL", "trebell/ministral3-8b-groundex")
MAX_DOC_CHARS = 30_000
MAX_MODEL_LEN = int(os.environ.get("GROUNDEX_MAX_MODEL_LEN", "16384"))
GPU_MEMORY = float(os.environ.get("GROUNDEX_GPU_MEMORY", "0.92"))

SYSTEM_PROMPT = (
    "You extract information from documents. You answer with one JSON object and nothing else, and you never state "
    "a value the document does not support."
)
INSTRUCTIONS = """Extract the fields listed below from the document.

Rules:
- Reply with one JSON object whose keys are exactly the listed field names, in the listed order.
- For a field the document states, give {"value": ..., "evidence": "..."}. The value uses the field's format. The evidence is the shortest passage of the document that states the value (one line or sentence), copied character for character.
- For a field the document does not state, give null. Do not guess or infer it from other fields.
- Formats: date = a string "YYYY-MM-DD"; number and integer = a JSON number without currency symbols, units or thousands separators; enum = exactly one of the listed options, as a string; string = the text as the document writes it.

Example of the reply's shape (not about this document):
{"invoice_date": {"value": "2024-03-01", "evidence": "Date: 1 March 2024"}, "total": {"value": 1250.5, "evidence": "Total due: $1,250.50"}, "po_number": null}"""

_llm = None


def llm():
    global _llm
    if _llm is None:
        from vllm import LLM

        _llm = LLM(
            model=MODEL,
            max_model_len=MAX_MODEL_LEN,
            config_format="hf",
            load_format="hf",
            tokenizer_mode="hf",
            gpu_memory_utilization=GPU_MEMORY,
        )
    return _llm


def parse_fields(text: str) -> list[dict]:
    """One field per line: name (type): description. Types: string, number, integer, date, enum[a|b|c]."""
    fields = []
    for line in text.splitlines():
        line = line.strip().lstrip("-").strip()
        if not line:
            continue
        m = re.match(r"^([a-z][a-z0-9_]*)\s*\(([^)]*)\)\s*:\s*(.+)$", line)
        if not m:
            raise gr.Error(f"Could not read this field line: {line!r}. Use: name (type): description")
        name, kind, desc = m.group(1), m.group(2).strip(), m.group(3).strip()
        if kind.startswith("enum"):
            opts = [o.strip() for o in kind[4:].strip("[] ").split("|") if o.strip()]
            fields.append({"name": name, "type": "enum", "options": opts, "description": desc})
        elif kind in ("string", "number", "integer", "date"):
            fields.append({"name": name, "type": kind, "description": desc})
        else:
            raise gr.Error(f"Unknown type {kind!r} in: {line!r}")
    if not fields:
        raise gr.Error("List at least one field.")
    return fields


def field_line(f: dict) -> str:
    kind = f"enum: {', '.join(f['options'])}" if f["type"] == "enum" else f["type"]
    return f"- {f['name']} ({kind}): {f['description']}"


def compact(s: str) -> str:
    return re.sub(r"\s+", "", s)


def extract(document: str, fields_text: str):
    document = document or ""
    if not document.strip():
        raise gr.Error("Paste a document first.")
    if len(document) > MAX_DOC_CHARS:
        raise gr.Error(f"The demo takes documents up to {MAX_DOC_CHARS:,} characters.")
    fields = parse_fields(fields_text)
    user = (
        f"{INSTRUCTIONS}\n\nFields:\n"
        + "\n".join(field_line(f) for f in fields)
        + f'\n\nDocument:\n"""\n{document}\n"""'
    )
    from vllm import SamplingParams

    out = llm().chat(
        [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
        SamplingParams(temperature=0.0, max_tokens=2048),
    )
    text = out[0].outputs[0].text.strip()
    try:
        obj = json.loads(text[text.find("{") : text.rfind("}") + 1])
    except ValueError:
        return text, "<p>The reply did not parse as JSON.</p>", []
    rows, spans = [], []
    doc_compact = compact(document)
    for f in fields:
        p = obj.get(f["name"])
        if p is None:
            rows.append([f["name"], "null (not stated)", "", ""])
            continue
        value = p.get("value") if isinstance(p, dict) else p
        ev = p.get("evidence", "") if isinstance(p, dict) else ""
        verbatim = bool(ev) and compact(ev) in doc_compact
        rows.append([f["name"], json.dumps(value, ensure_ascii=False), ev, "yes" if verbatim else "no"])
        if verbatim and ev in document:
            spans.append(ev)
    marked = html.escape(document)
    for ev in sorted(set(spans), key=len, reverse=True):
        e = html.escape(ev)
        marked = marked.replace(e, f"<mark>{e}</mark>")
    view = f"<div style='white-space:pre-wrap;font-family:monospace;font-size:13px'>{marked}</div>"
    return json.dumps(obj, indent=1, ensure_ascii=False), view, rows


EXAMPLE_FIELDS = """employee_name (string): Name of the employee the statement is for.
pay_date (date): Date the pay is issued.
gross_pay (number): Gross pay for this pay period, before deductions.
income_tax (number): Federal income tax withheld this pay period (current column, not year to date).
social_security (number): Social Security (OASDI) tax withheld this pay period.
net_pay (number): Net pay for this pay period, after deductions.
job_title (string): The employee's job title."""

with gr.Blocks(title="groundex: grounded document extraction") as demo:
    gr.Markdown(
        "# groundex: grounded document extraction\n"
        "Ministral 3 8B fine-tuned with Halo to fill a list of fields from a document. Each value comes with a verbatim "
        "quote from the document, or `null` when the document does not state it. Writeup: "
        "[huggingface.co/spaces/trebell/groundex](https://huggingface.co/spaces/trebell/groundex). "
        "The Space sleeps when idle; the first request after a pause waits a few minutes while the model loads."
    )
    with gr.Row():
        doc = gr.Textbox(label="Document (plain text or markdown)", lines=18)
        flds = gr.Textbox(label="Fields, one per line: name (type): description", lines=18, value=EXAMPLE_FIELDS)
    example_doc = (Path(__file__).parent / "examples" / "epa-les-sample.md").read_text(encoding="utf-8")
    gr.Examples(
        [[example_doc, EXAMPLE_FIELDS]],
        [doc, flds],
        label="Example: the EPA's sample leave and earnings statement (public domain, fictitious data)",
    )
    go = gr.Button("Extract", variant="primary")
    table = gr.Dataframe(headers=["field", "value", "evidence", "quote found verbatim"], label="Fields")
    with gr.Row():
        js = gr.Code(label="Reply (JSON)", language="json")
        view = gr.HTML(label="Document with the quoted evidence highlighted")
    go.click(extract, [doc, flds], [js, view, table])

if __name__ == "__main__":
    demo.queue(max_size=8).launch()
