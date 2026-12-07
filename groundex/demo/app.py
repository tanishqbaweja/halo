"""groundex demo: paste a document, list the fields you want, and get one JSON object back in which every value carries
a verbatim quote of where the document states it (or null when it does not).

Runs trebell/ministral3-8b-groundex on one GPU behind `vllm serve`, the evaluation's own serving path, with its flags,
prompt and greedy settings (groundex/scripts/eval.sh); eager mode (no compile or CUDA-graph capture) keeps the cold
start short. The Space sleeps when idle; it starts loading the model as soon as it wakes, shows the progress, and the
first request waits for it.
"""

from __future__ import annotations

import html
import importlib.util
import json
import os
import re
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import gradio as gr

MODEL = os.environ.get("GROUNDEX_MODEL", "trebell/ministral3-8b-groundex")
MAX_DOC_CHARS = 30_000
MAX_MODEL_LEN = int(os.environ.get("GROUNDEX_MAX_MODEL_LEN", "16384"))
GPU_MEMORY = float(os.environ.get("GROUNDEX_GPU_MEMORY", "0.92"))
PORT = 8000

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

_ready = threading.Event()
_state: dict = {"stage": "starting", "done": 0, "total": 0, "t0": time.time(), "error": ""}


def _log(msg: str) -> None:
    print(f"[groundex-demo] {time.strftime('%H:%M:%S')} {msg}", flush=True)


def _load() -> None:
    """Download the weights (progress in the log and on the page), then start vLLM. Runs once, when the Space wakes."""
    try:
        from huggingface_hub import HfApi, snapshot_download

        _log(f"hf_xet installed: {importlib.util.find_spec('hf_xet') is not None}")
        info = HfApi().model_info(MODEL, files_metadata=True)
        _state["total"] = sum(s.size or 0 for s in info.siblings)
        _state["stage"] = "downloading the weights"
        blobs = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
        blobs = blobs / ("models--" + MODEL.replace("/", "--")) / "blobs"
        stop = threading.Event()

        def watch() -> None:
            while not stop.wait(10):
                _state["done"] = sum(f.stat().st_size for f in blobs.glob("*") if f.is_file()) if blobs.is_dir() else 0
                _log(f"downloaded {_state['done'] / 1e9:.1f} of {_state['total'] / 1e9:.1f} GB")

        threading.Thread(target=watch, daemon=True).start()
        t = time.time()
        path = snapshot_download(MODEL)
        stop.set()
        _state["done"] = _state["total"]
        _log(f"download done in {time.time() - t:.0f} s")
        _state["stage"] = "loading the model onto the GPU"
        # the evaluation's own serving path (vllm serve, its flags), in a separate process; output goes to the Space log
        cmd = [
            "vllm", "serve", path, "--served-model-name", "model", "--max-model-len", str(MAX_MODEL_LEN),
            "--config-format", "hf", "--load-format", "hf", "--tokenizer-mode", "hf",
            "--gpu-memory-utilization", str(GPU_MEMORY), "--port", str(PORT),
            "--enforce-eager",  # no compile or CUDA-graph capture: a shorter cold start, slightly slower replies
        ]  # fmt: skip
        t = time.time()
        proc = subprocess.Popen(cmd)
        while proc.poll() is None:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5) as r:
                    if r.status == 200:
                        break
            except OSError:
                pass
            time.sleep(5)
        if proc.poll() is not None:
            raise RuntimeError(f"vllm serve exited with code {proc.returncode}")
        _log(f"engine ready in {time.time() - t:.0f} s ({time.time() - _state['t0']:.0f} s since the app started)")
        _state["stage"] = "ready"
        _ready.set()
    except Exception as e:  # noqa: BLE001  (shown on the page and in the log)
        _state["stage"], _state["error"] = "error", f"{type(e).__name__}: {e}"
        _log(f"load failed: {_state['error']}")


def status_text() -> str:
    s, waited = _state["stage"], time.time() - _state["t0"]
    if s == "ready":
        return "**Model: ready.**"
    if s == "error":
        return f"**Model: failed to load** ({_state['error'][:200]}). The Space owner has to restart it."
    if s == "downloading the weights" and _state["total"]:
        return (
            f"**Model: {s}**, {_state['done'] / 1e9:.1f} of {_state['total'] / 1e9:.1f} GB ({waited / 60:.0f} min since "
            "the Space woke). The first request waits until it is ready."
        )
    return f"**Model: {s}** ({waited / 60:.0f} min since the Space woke). The first request waits until it is ready."


def chat(messages: list[dict]) -> str:
    """One greedy completion from the local vllm serve, with the evaluation's sampling settings."""
    if not _ready.wait(timeout=20 * 60):
        raise gr.Error(f"The model is not ready yet: {_state['stage']}. Try again in a few minutes.")
    body = {"model": "model", "messages": messages, "temperature": 0.0, "top_p": 1.0, "max_tokens": 2048, "seed": 0}
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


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
    text = chat([{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]).strip()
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
        "The Space sleeps when idle; after a pause the model loads again (progress below), and the first request "
        "waits for it."
    )
    status = gr.Markdown(status_text())
    gr.Timer(5).tick(status_text, None, status)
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
    threading.Thread(target=_load, daemon=True).start()  # load as soon as the Space wakes, not at the first request
    demo.queue(max_size=8).launch()
