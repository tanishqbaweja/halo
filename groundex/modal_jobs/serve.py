"""groundex served from Modal for the showcase's Try it page (D42): the released checkpoint on one L4, scaled to zero.

    modal deploy modal_jobs/serve.py
    python scripts/serve_check.py            (GROUNDEX_SERVE_URL and GROUNDEX_SERVE_KEY in the environment)

`Groundex` serves /vol/ckpt/sft-v3/merged (the released checkpoint, also at trebell/ministral3-8b-groundex) with
vLLM 0.32 in BF16 on one L4 (24 GB), with the evaluation's chat template, greedy decoding, at most 2,048 output tokens
and the 16,384-token window. Unlike the evaluation (vllm serve on an H100 with many requests in flight) it runs one
request at a time through vLLM's offline engine, in eager mode (with CUDA graphs the L4 has too little memory left for
that window), so a reply can differ from the evaluation's in rare tokens. At most one GPU container runs, and it scales
to zero after two idle minutes.

The GPU class has no web endpoint of its own. `web`, one small CPU container taking up to 32 requests at once, checks
a shared key before it reads a request (the Modal secret groundex-serve, SERVE_KEY; never printed or committed), then
the input (characters, field lines, and prompt tokens with the checkpoint's own tokenizer) and the request caps per UTC
day and in all (counted under a lock in a modal.Dict; no new GPU work after END). It then starts the GPU call and
answers at once with its id; the caller polls for the result. Only ids this app issued are answered, and a cancel
terminates the GPU container, so an interrupted request never leaves state behind for the next one:

    POST /extract {"document", "fields"} -> 202 {"call_id"}     GET /result/<call_id> -> 200 the result, 202 running
    POST /cancel/<call_id> -> 200                                 POST /warm -> 202 (starts the GPU container)
"""

from __future__ import annotations

import hmac
import os
import re
import threading
import time
from pathlib import Path

import modal

VLLM_VERSION = "0.32.0"
MODEL = "/vol/ckpt/sft-v3/merged"
STAGING = Path(__file__).resolve().parent.parent
MAX_DOCUMENT_CHARS = 30_000
MAX_FIELDS_CHARS = 4_000
WINDOW, MAX_NEW = 16_384, 2_048
MAX_PROMPT_TOKENS = WINDOW - MAX_NEW - 64  # room for the chat template's own tokens
CAPS = {"extract_day": 20, "extract_total": 100, "warm_day": 10, "warm_total": 40}
END = "2026-12-31"  # after this UTC date no new GPU work starts (extract and warm answer 429)
CALL_ID = re.compile(r"^fc-[0-9A-Za-z]+$")

app = modal.App("groundex-serve")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
usage = modal.Dict.from_name("groundex-serve-usage", create_if_missing=True)
issued = modal.Dict.from_name("groundex-serve-calls", create_if_missing=True)
secret = modal.Secret.from_name("groundex-serve")
SRC = (STAGING / "groundex", "/root/src/groundex")
gpu_image = (
    # the evaluation's vLLM setup (modal_jobs/eval_vllm.py): Python 3.12 on a CUDA 13.0.2 devel base, vLLM 0.32.0
    modal.Image.from_registry("nvidia/cuda:13.0.2-devel-ubuntu24.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install(f"vllm=={VLLM_VERSION}")
    .env(
        {
            "HF_HOME": "/vol/hf",
            "PYTHONPATH": "/root/src",
            "VLLM_LOGGING_LEVEL": "WARNING",
            "CUDA_HOME": "/usr/local/cuda",
        }
    )
    .add_local_dir(*SRC, ignore=["__pycache__", "*.pyc"])
)
web_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("fastapi[standard]==0.115.12", "tokenizers==0.22.1")
    .env({"PYTHONPATH": "/root/src"})
    .add_local_dir(*SRC, ignore=["__pycache__", "*.pyc"])  # groundex's prompt and field-line parser (standard library)
)


def _retire() -> None:
    """Stop this container taking inputs (its engine is in doubt); the next call gets a fresh container."""
    try:
        import modal.experimental

        modal.experimental.stop_fetching_inputs()
    except Exception:
        pass


@app.cls(image=gpu_image, gpu="L4", volumes={"/vol": volume}, max_containers=1, scaledown_window=120, timeout=600)
class Groundex:
    @modal.enter()
    def load(self) -> None:
        from vllm import LLM, SamplingParams

        t0 = time.time()
        self.llm = LLM(
            model=MODEL,
            max_model_len=WINDOW,
            config_format="hf",
            load_format="hf",
            tokenizer_mode="hf",
            gpu_memory_utilization=0.92,
            enforce_eager=True,  # with CUDA graphs the L4 has too little KV cache left for the 16,384-token window
        )
        # a short warm-up so the first visitor's request does not pay for it
        self.llm.chat([{"role": "user", "content": "Reply with {}"}], SamplingParams(max_tokens=8), use_tqdm=False)
        self.load_seconds = round(time.time() - t0, 1)
        self.served = 0

    @modal.method()
    def warm(self) -> dict:
        return {"load_seconds": self.load_seconds, "served": self.served}

    @modal.method()
    def extract(self, document: str, fields_text: str, requested_at: float) -> dict:
        from vllm import SamplingParams

        from groundex.prompt import messages
        from groundex.quote_check import parse_fields

        t0 = time.time()
        prompt = messages({"document": document, "fields": parse_fields(fields_text)})
        try:
            out = self.llm.chat(prompt, SamplingParams(temperature=0, max_tokens=MAX_NEW), use_tqdm=False)
        except Exception as e:  # vLLM's input validation, whatever its class, or an engine failure
            if "maximum model length" in str(e) or "too long" in str(e).lower():
                return {"error": "The document is too long for the model's window.", "bad_input": True}
            _retire()
            raise
        if len(out) != 1:  # anything but exactly our reply means state left over in the engine: never return it
            _retire()
            raise RuntimeError(f"the engine returned {len(out)} replies for one request")
        first = self.served == 0
        self.served += 1
        o = out[0].outputs[0]
        return {
            "reply": o.text,
            "finish_reason": o.finish_reason,
            "completion_tokens": len(o.token_ids),
            "seconds": round(time.time() - t0, 2),  # generation only
            "waited_seconds": round(t0 - requested_at, 2),  # from the call's start: getting a GPU, start-up, loading
            "first_in_container": first,
            "load_seconds": self.load_seconds,
            "gpu": "L4",
        }


@app.function(image=modal.Image.debian_slim(python_version="3.12"), schedule=modal.Period(days=1), timeout=60)
def keep_totals() -> None:
    """Read the "in all" counters once a day: a modal.Dict entry expires after seven days without reads or writes."""
    for key in ("extract:total", "warm:total"):
        usage.get(key)


_lock = threading.Lock()


def _count(kind: str) -> str | None:
    """Count one request of `kind` under the lock (one web container); the reason it is refused, or None."""
    with _lock:
        day = time.strftime("%Y-%m-%d", time.gmtime())
        if day > END:
            return "This endpoint has closed; try the demo Space instead."
        k_day, k_all = f"{kind}:{day}", f"{kind}:total"
        n_day, n_all = usage.get(k_day, 0), usage.get(k_all, 0)
        if n_day >= CAPS[f"{kind}_day"]:
            return f"Today's limit of {CAPS[f'{kind}_day']} requests is reached; try the demo Space instead."
        if n_all >= CAPS[f"{kind}_total"]:
            return f"This endpoint's limit of {CAPS[f'{kind}_total']} requests is reached; try the demo Space instead."
        usage[k_day] = n_day + 1
        usage[k_all] = n_all + 1
        return None


def _authorised(key: str | None) -> bool:
    expected = os.environ.get("SERVE_KEY", "").encode()
    return bool(expected) and key is not None and hmac.compare_digest(key.encode("utf-8", "replace"), expected)


@app.function(image=web_image, secrets=[secret], volumes={"/vol": volume}, timeout=120, max_containers=1)
@modal.concurrent(max_inputs=32)
@modal.asgi_app()
def web():
    """The keyed CPU front; see the module's docstring for the routes."""
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse
    from tokenizers import Tokenizer

    from groundex.prompt import messages
    from groundex.quote_check import parse_fields

    tok = Tokenizer.from_file(f"{MODEL}/tokenizer.json")
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @api.middleware("http")
    async def key_first(request: Request, call_next):
        if not _authorised(request.headers.get("x-groundex-key")):
            return JSONResponse({"error": "not authorised"}, status_code=401)
        return await call_next(request)

    def known(call_id: str) -> bool:
        return bool(CALL_ID.match(call_id)) and issued.get(call_id) is not None

    @api.post("/extract")
    def extract(body: dict):
        document, fields_text = str(body.get("document") or ""), str(body.get("fields") or "")
        if not document.strip() or not fields_text.strip():
            return JSONResponse({"error": "Give a document and at least one field line."}, status_code=400)
        if len(document) > MAX_DOCUMENT_CHARS:
            return JSONResponse({"error": f"At most {MAX_DOCUMENT_CHARS:,} characters of document."}, status_code=400)
        if len(fields_text) > MAX_FIELDS_CHARS:
            return JSONResponse({"error": f"At most {MAX_FIELDS_CHARS:,} characters of field lines."}, status_code=400)
        try:
            prompt = messages({"document": document, "fields": parse_fields(fields_text)})
        except ValueError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        n = sum(len(tok.encode(m["content"], add_special_tokens=False).ids) for m in prompt)
        if n > MAX_PROMPT_TOKENS:
            return JSONResponse(
                {
                    "error": f"The document and fields come to {n:,} tokens; the model takes at most {MAX_PROMPT_TOKENS:,}."
                },
                status_code=400,
            )
        refused = _count("extract")
        if refused:
            return JSONResponse({"error": refused}, status_code=429)
        call = Groundex().extract.spawn(document, fields_text, time.time())
        issued[call.object_id] = time.time()
        return JSONResponse({"call_id": call.object_id}, status_code=202)

    @api.get("/result/{call_id}")
    def result(call_id: str):
        if not known(call_id):
            return JSONResponse({"error": "unknown call"}, status_code=404)
        try:
            res = modal.FunctionCall.from_id(call_id).get(timeout=20)
        except (modal.exception.FunctionTimeoutError, modal.exception.OutputExpiredError) as e:
            return JSONResponse({"error": f"The call is over: {type(e).__name__}"}, status_code=502)
        except (TimeoutError, modal.exception.TimeoutError):
            return JSONResponse({"status": "running"}, status_code=202)
        except BaseException as e:  # a cancelled or failed call
            return JSONResponse({"error": f"The call failed: {type(e).__name__}"}, status_code=502)
        if not isinstance(res, dict):
            return JSONResponse({"error": "unexpected result"}, status_code=502)
        if res.get("bad_input"):
            return JSONResponse({"error": res["error"]}, status_code=400)
        return res

    @api.post("/cancel/{call_id}")
    def cancel(call_id: str):
        if not known(call_id):
            return JSONResponse({"error": "unknown call"}, status_code=404)
        try:
            modal.FunctionCall.from_id(call_id).cancel(terminate_containers=True)
        except Exception as e:
            return JSONResponse({"error": f"Could not cancel: {type(e).__name__}"}, status_code=502)
        return {"status": "cancelled"}

    @api.post("/warm")
    def warm():
        refused = _count("warm")
        if refused:
            return JSONResponse({"error": refused}, status_code=429)
        Groundex().warm.spawn()
        return JSONResponse({"status": "warming"}, status_code=202)

    return api
