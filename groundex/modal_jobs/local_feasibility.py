"""Can groundex run on one 24 GB GPU? Serve it on a Modal L4 (24 GB) in BF16 or FP8 and measure accuracy, latency
and memory: a feasibility measurement on a stated setup, not an efficiency claim against the base model.

    modal run modal_jobs/local_feasibility.py --model trebell/ministral3-8b-groundex --tag l4-fp8 --quantization fp8

Accuracy: the same scorer and greedy settings as every reported number, on eval seed 4 and the 22 real documents
(item files on the Volume). Latency: 50 seed-4 items sent one at a time (median and 90th percentile seconds per
document). Throughput: 100 seed-4 items with 8 requests in flight (documents per minute). Memory: the GPU memory in use
after the model is loaded and at the end (nvidia-smi). Results go to /vol/evals/<tag>/feasibility.json.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import statistics
import subprocess
import time
from pathlib import Path

import modal

VLLM_VERSION = "0.32.0"
STAGING = Path(__file__).resolve().parent.parent

app = modal.App("groundex-local-feasibility")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
image = (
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
    .add_local_dir(STAGING / "groundex", "/root/src/groundex", ignore=["__pycache__", "*.pyc"])
)


def _gpu_mem_mib() -> int:
    out = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True
    ).stdout
    return int(out.strip().splitlines()[0]) if out.strip() else -1


def _wait(proc: subprocess.Popen, limit_s: int = 25 * 60) -> None:
    import urllib.request

    t0 = time.time()
    while time.time() - t0 < limit_s:
        if proc.poll() is not None:
            raise RuntimeError(f"vLLM exited with code {proc.returncode}")
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5) as r:
                if r.status == 200:
                    return
        except OSError:
            pass
        time.sleep(5)
    raise TimeoutError("vLLM did not become healthy")


@app.function(image=image, gpu="L4", volumes={"/vol": volume}, timeout=75 * 60)
def measure(model: str, tag: str, quantization: str = "", max_model_len: int = 16384) -> dict:
    from groundex.client import ChatClient
    from groundex.prompt import messages
    from groundex.run_eval import run

    out_dir = Path("/vol/evals") / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = ["vllm", "serve", model, "--served-model-name", "model", "--max-model-len", str(max_model_len)]
    cmd += [
        "--config-format",
        "hf",
        "--load-format",
        "hf",
        "--tokenizer-mode",
        "hf",
        "--gpu-memory-utilization",
        "0.92",
    ]
    cmd += ["--port", "8000"] + (["--quantization", quantization] if quantization else [])
    log = open(out_dir / "vllm.log", "a", encoding="utf-8")  # noqa: SIM115
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    res: dict = {
        "model": model,
        "gpu": "L4 (24 GB)",
        "quantization": quantization or "none (bf16)",
        "vllm_cmd": " ".join(cmd),
    }
    try:
        _wait(proc)
        res["startup_s"] = round(time.time() - t0)
        res["gpu_mem_mib_after_load"] = _gpu_mem_mib()
        for name, data in (("seed4", "/vol/data/eval/eval-s4-n500.jsonl"), ("real", "/vol/data/eval/real-v2.jsonl")):
            sub = out_dir / name
            sub.mkdir(parents=True, exist_ok=True)
            args = argparse.Namespace(
                model="model",
                model_id=f"{model}|{quantization or 'bf16'}|L4",
                seed=0,
                data=data,
                gen_seed=1,
                n=0,
                limit=0,
                base_url="http://127.0.0.1:8000/v1",
                api_key_env="",
                env_file="",
                seed_param="seed",
                temperature=0.0,
                top_p=1.0,
                max_tokens=2048,
                workers=16,
                timeout=900.0,
                out=str(sub),
            )
            t1 = time.time()
            m = run(args)
            res[name] = {
                k: m.get(k)
                for k in (
                    "strict_f1",
                    "value_f1",
                    "doc_exact_rate",
                    "hallucination_rate",
                    "json_ok_rate",
                    "missing_replies",
                )
            }
            res[name]["eval_s"] = round(time.time() - t1)
            volume.commit()
        items = [
            json.loads(x)
            for x in Path("/vol/data/eval/eval-s4-n500.jsonl").read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
        client = ChatClient("http://127.0.0.1:8000/v1", None, timeout=900.0)
        params = {"temperature": 0.0, "top_p": 1.0, "max_tokens": 2048}
        lat, toks = [], []
        for it in items[:50]:  # batch 1: one request at a time
            t2 = time.time()
            r = client.complete(messages(it), "model", **params)
            lat.append(time.time() - t2)
            toks.append(r.get("usage", {}).get("completion_tokens", 0))
        res["batch1_latency_s"] = {
            "median": round(statistics.median(lat), 2),
            "p90": round(sorted(lat)[int(0.9 * (len(lat) - 1))], 2),
            "mean_output_tokens": round(statistics.mean(toks), 1),
        }
        t3 = time.time()
        with cf.ThreadPoolExecutor(8) as pool:  # 8 requests in flight
            list(pool.map(lambda it: client.complete(messages(it), "model", **params), items[50:150]))
        res["throughput_8_in_flight_docs_per_min"] = round(100 / ((time.time() - t3) / 60), 1)
        res["gpu_mem_mib_end"] = _gpu_mem_mib()
        (out_dir / "feasibility.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        return res
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
        volume.commit()


@app.local_entrypoint()
def main(model: str, tag: str, quantization: str = "", max_model_len: int = 16384) -> None:
    print(
        json.dumps(
            measure.remote(model=model, tag=tag, quantization=quantization, max_model_len=max_model_len), indent=1
        )
    )
