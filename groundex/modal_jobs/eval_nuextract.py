"""An open extraction model as a baseline: NuExtract 2.0 8B (numind/NuExtract-2.0-8B, MIT) on the same items.

NuExtract takes the document and a JSON template of the fields and returns the values only (no evidence), so it is
compared on value-level metrics. The template is built from each item's fields (string -> "verbatim-string",
date -> "date-time", number -> "number", integer -> "integer", enum -> its options); the reply is turned into the
eval's format ({"value": v, "evidence": ""} per field, or null), with a date-time value cut to its YYYY-MM-DD part.
Served with vLLM 0.32.0 as the model card says (`--trust-remote-code --chat-template-content-format openai`), greedy,
at most 2,048 output tokens, max model length 16,384. Replies land in /vol/evals/<tag>/<set>/replies.jsonl.

    modal run --detach modal_jobs/eval_nuextract.py::spawn --tag nuextract --sets sroie-v1,real-v2,eval-s4-n500
"""

from __future__ import annotations

import concurrent.futures as cf
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

import modal

MODEL = "numind/NuExtract-2.0-8B"
REVISION = "a470f0b5dd0b42fa7182cdbe7c6113a232f671e4"
app = modal.App("groundex-nuextract")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
image = (
    modal.Image.from_registry("nvidia/cuda:13.0.2-devel-ubuntu24.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install("vllm==0.32.0")
    .env({"HF_HOME": "/vol/hf", "CUDA_HOME": "/usr/local/cuda", "VLLM_LOGGING_LEVEL": "WARNING"})
)
TYPES = {"string": "verbatim-string", "date": "date-time", "number": "number", "integer": "integer"}


def template(fields: list[dict]) -> str:
    t = {f["name"]: (list(f["options"]) if f["type"] == "enum" else TYPES[f["type"]]) for f in fields}
    return json.dumps(t, indent=4)


def to_reply(fields: list[dict], text: str) -> str:
    """NuExtract's JSON values in the eval's reply format; an unparseable reply is kept as it is (it scores 0)."""
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return text
    if not isinstance(obj, dict):
        return text
    out = {}
    for f in fields:
        v = obj.get(f["name"])
        if v is None or v == "" or v == []:
            out[f["name"]] = None
            continue
        if f["type"] == "date" and isinstance(v, str):
            v = v[:10]
        out[f["name"]] = {"value": v, "evidence": ""}
    return json.dumps(out, ensure_ascii=False)


def ask(url: str, item: dict) -> dict:
    body = {
        "model": MODEL,
        "temperature": 0.0,
        "top_p": 1.0,
        "max_tokens": 2048,
        "messages": [{"role": "user", "content": [{"type": "text", "text": item["document"]}]}],
        "chat_template_kwargs": {"template": template(item["fields"])},
    }
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.loads(r.read())
            raw = d["choices"][0]["message"]["content"] or ""
            return {
                "id": item["id"],
                "raw": raw,
                "text": to_reply(item["fields"], raw),
                "finish_reason": d["choices"][0].get("finish_reason"),
            }
        except Exception as e:  # noqa: BLE001 - retried, then recorded
            err = f"{type(e).__name__}: {e}"
            time.sleep(5 * (attempt + 1))
    return {"id": item["id"], "raw": "", "text": "", "error": err}


@app.function(image=image, gpu="H100", volumes={"/vol": volume}, timeout=90 * 60)
def evaluate(tag: str, sets: str) -> dict:
    out_dir = Path("/vol/evals") / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    log = open(out_dir / "vllm.log", "w")  # noqa: SIM115 - stays open while the server runs; closed at the end
    cmd = [
        "vllm",
        "serve",
        MODEL,
        "--revision",
        REVISION,
        "--trust-remote-code",
        "--chat-template-content-format",
        "openai",
        "--limit-mm-per-prompt",
        '{"image": 0}',
        "--max-model-len",
        "16384",
        "--gpu-memory-utilization",
        "0.90",
        "--port",
        "8000",
    ]
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env={**os.environ})
    t0 = time.time()
    while True:
        try:
            urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5)
            break
        except Exception:  # noqa: BLE001 - not up yet
            if proc.poll() is not None or time.time() - t0 > 1500:
                raise RuntimeError("vLLM did not start; see vllm.log") from None
            time.sleep(5)
    summary = {
        "model": MODEL,
        "revision": REVISION,
        "vllm_cmd": " ".join(cmd),
        "vllm_startup_s": round(time.time() - t0),
        "sets": {},
    }
    for name in [s for s in sets.split(",") if s]:
        with open(f"/vol/data/eval/{name}.jsonl", encoding="utf-8") as fh:
            items = [json.loads(x) for x in fh]
        t1 = time.time()
        with cf.ThreadPoolExecutor(32) as ex:
            rows = list(ex.map(lambda it: ask("http://127.0.0.1:8000/v1/chat/completions", it), items))
        sub = out_dir / name
        sub.mkdir(parents=True, exist_ok=True)
        with open(sub / "replies.jsonl", "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        summary["sets"][name] = {
            "items": len(items),
            "errors": sum("error" in r for r in rows),
            "length_stops": sum(r.get("finish_reason") == "length" for r in rows),
            "eval_s": round(time.time() - t1),
        }
    proc.terminate()
    log.close()
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    volume.commit()
    return summary


@app.local_entrypoint()
def spawn(tag: str, sets: str) -> None:
    evaluate.spawn(tag=tag, sets=sets)
    print(json.dumps({"spawned": True, "tag": tag}))
