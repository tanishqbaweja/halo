"""A check before changing modal_jobs/serve.py: does a GPU memory snapshot shorten the Try it page's cold start?

    modal deploy modal_jobs/serve_snapcheck.py
    <Modal client's python> scripts/serve_snapcheck.py --gpu A10G --out results/runs/20261212-serve-snapshot/check-a10g.json
    modal app stop groundex-serve-snapcheck

The class below is serve.py's `Groundex` (same checkpoint, vLLM 0.32 offline engine in eager mode, 16,384-token
window, greedy decoding, at most 2,048 new tokens) with three changes under test: Modal's memory snapshots with GPU
snapshots on (alpha); vLLM's sleep mode, so the engine starts, warms up and sleeps (level 1: weights copied to CPU
memory, KV cache freed) inside `@modal.enter(snap=True)` before Modal takes the snapshot, and a cold start restores
the snapshot and wakes the engine; and the GPU type, set by GROUNDEX_SNAPCHECK_GPU at deploy time (A10G or L4, both
24 GB). Snapshots exist only for deployed apps; Modal makes them during the first few cold starts. `scaledown_window`
is 2 s so that every call after a short idle is a cold start. No web front, no keys, no counters: the check script
calls the class directly and the app is stopped afterwards.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import modal

VLLM_VERSION = "0.32.0"
MODEL = "/vol/ckpt/sft-v3/merged"
STAGING = Path(__file__).resolve().parent.parent
WINDOW, MAX_NEW = 16_384, 2_048
GPU = os.environ.get("GROUNDEX_SNAPCHECK_GPU", "A10G")

app = modal.App("groundex-serve-snapcheck")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
SRC = (STAGING / "groundex", "/root/src/groundex")
gpu_image = (
    modal.Image.from_registry("nvidia/cuda:13.0.2-devel-ubuntu24.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install(f"vllm=={VLLM_VERSION}")
    .env(
        {
            "HF_HOME": "/vol/hf",
            "PYTHONPATH": "/root/src",
            "VLLM_LOGGING_LEVEL": "WARNING",
            "CUDA_HOME": "/usr/local/cuda",
            "TORCHINDUCTOR_COMPILE_THREADS": "1",  # Modal's advice for snapshots
        }
    )
    .add_local_dir(*SRC, ignore=["__pycache__", "*.pyc"])
)


@app.cls(
    image=gpu_image,
    gpu=GPU,
    volumes={"/vol": volume},
    max_containers=1,
    scaledown_window=2,
    timeout=600,
    memory=32_768,  # the sleeping engine keeps the 16 GB of weights in CPU memory
    enable_memory_snapshot=True,
    experimental_options={"enable_gpu_snapshot": True},
)
class Groundex:
    @modal.enter(snap=True)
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
            enforce_eager=True,
            enable_sleep_mode=True,
        )
        self.llm.chat([{"role": "user", "content": "Reply with {}"}], SamplingParams(max_tokens=8), use_tqdm=False)
        self.llm.sleep(level=1)
        self.load_seconds = round(time.time() - t0, 1)
        self.loaded_at = time.time()
        self.boots = 0

    @modal.enter(snap=False)
    def wake(self) -> None:
        from vllm import SamplingParams

        t0 = time.time()
        self.boot_started = t0
        self.restored = t0 - self.loaded_at > 20  # load ran in an earlier container: this one is a restore
        self.llm.wake_up()
        self.llm.chat([{"role": "user", "content": "Reply with {}"}], SamplingParams(max_tokens=8), use_tqdm=False)
        self.wake_seconds = round(time.time() - t0, 1)
        self.boots += 1
        self.served = 0

    def _info(self) -> dict:
        return {
            "restored_from_snapshot": self.restored,
            "load_seconds_when_snapshotted": self.load_seconds,
            "wake_seconds": self.wake_seconds,
            "gpu": GPU,
        }

    @modal.method()
    def warm(self, requested_at: float) -> dict:
        return {"waited_seconds": round(time.time() - requested_at, 2), **self._info()}

    @modal.method()
    def extract(self, document: str, fields_text: str, requested_at: float) -> dict:
        from vllm import SamplingParams

        from groundex.prompt import messages
        from groundex.quote_check import parse_fields

        t0 = time.time()
        prompt = messages({"document": document, "fields": parse_fields(fields_text)})
        out = self.llm.chat(prompt, SamplingParams(temperature=0, max_tokens=MAX_NEW), use_tqdm=False)
        first = self.served == 0
        self.served += 1
        o = out[0].outputs[0]
        return {
            "reply": o.text,
            "finish_reason": o.finish_reason,
            "completion_tokens": len(o.token_ids),
            "seconds": round(time.time() - t0, 2),
            "waited_seconds": round(t0 - requested_at, 2),
            "first_in_container": first,
            **self._info(),
        }
