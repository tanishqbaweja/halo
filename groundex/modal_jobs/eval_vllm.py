"""Evaluate a model on Modal: serve it with vLLM on one H100 and run our evals against it; results stay on the Volume.

    modal run modal_jobs/eval_vllm.py --model mistralai/Ministral-3-8B-Instruct-2512-BF16 --tag base-pilot --n 100

Options: --general-check also runs the general-skills pre-check (math, knowledge, IFEval, tool use; IFEval is scored
afterwards in a small CPU container that has lm-eval); --general-in/--general-out generate the served model's own
answers to general prompts (the regularisation rows for SFT).

The model is a Hub ID or a path on the `groundex` Volume (e.g. /vol/ckpt/sft-v1/merged). Base and fine-tuned models
are served the same way: the transformers route (`--config-format hf`) with a 16,384-token window, which is where
Ministral 3's llama-4 query scale starts, so vLLM and training agree on every position we use.
"""

from __future__ import annotations

import json
import subprocess
import time
import urllib.request
from pathlib import Path

import modal

VLLM_VERSION = "0.32.0"
STAGING = Path(__file__).resolve().parent.parent

app = modal.App("groundex-eval")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
image = (
    # Modal's standard vLLM setup: its own Python 3.12 with the vLLM release that Halo 1.3.0's rollout image carries
    # (public.ecr.aws/whitecircle/halo:vllm-0.32.0-1.3.0). That image itself does not start under Modal's runtime
    # (no `python`, and Modal cannot import its own dependencies there), so the version is matched instead.
    # on a CUDA 13.0.2 devel base (as that image is), since vLLM compiles some kernels at start and needs nvcc
    modal.Image.from_registry("nvidia/cuda:13.0.2-devel-ubuntu24.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install(f"vllm=={VLLM_VERSION}")
    .env({"HF_HOME": "/vol/hf", "PYTHONPATH": "/root/src", "VLLM_LOGGING_LEVEL": "WARNING",
          "CUDA_HOME": "/usr/local/cuda"})
    .add_local_dir(STAGING / "data" / "general_check", "/root/data/general_check")
    .add_local_dir(STAGING / "groundex", "/root/src/groundex", ignore=["__pycache__", "*.pyc"])
)
score_image = (
    modal.Image.debian_slim(python_version="3.12")
    # lm-eval 0.4.9 imports transformers.AutoModelForVision2Seq, which transformers 5 removed
    .pip_install("lm-eval==0.4.9", "transformers==4.57.3", "langdetect==1.0.9", "immutabledict==4.2.1", "nltk==3.9.1")
    .run_commands("python -c \"import nltk; nltk.download('punkt'); nltk.download('punkt_tab')\"")
    .env({"PYTHONPATH": "/root/src"})
    .add_local_dir(STAGING / "data" / "general_check", "/root/data/general_check")
    .add_local_dir(STAGING / "groundex", "/root/src/groundex", ignore=["__pycache__", "*.pyc"])
)


def _wait_healthy(proc: subprocess.Popen, url: str, limit_s: int) -> None:
    t0 = time.time()
    while time.time() - t0 < limit_s:
        if proc.poll() is not None:
            raise RuntimeError(f"vLLM exited with code {proc.returncode}")
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                if r.status == 200:
                    return
        except OSError:
            pass
        time.sleep(5)
    raise TimeoutError("vLLM did not become healthy in time")


def _general_answers(prompts_path: str, out_path: str, model_label: str) -> dict:
    """The served model's own answers to general prompts (temperature 0.15, 1,024 tokens; truncated answers dropped)."""
    import concurrent.futures as cf

    from groundex.client import ChatClient
    from groundex.general import general_row, prompt_messages

    prompts = [json.loads(x) for x in Path(prompts_path).read_text(encoding="utf-8").splitlines() if x.strip()]
    client = ChatClient("http://127.0.0.1:8000/v1", None, timeout=600.0)
    kept, dropped = [], 0
    with cf.ThreadPoolExecutor(32) as pool:
        futs = {pool.submit(client.complete, prompt_messages(p["prompt"]), "model", temperature=0.15, top_p=1.0,
                            max_tokens=1024, seed=0): p for p in prompts}
        for fut in cf.as_completed(futs):
            res = fut.result()
            if res["finish_reason"] != "stop" or not res["text"].strip():
                dropped += 1
                continue
            kept.append(general_row(futs[fut], res["text"].strip(), model_label))
    kept.sort(key=lambda r: r["id"])
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
    return {"general_kept": len(kept), "general_dropped": dropped, "general_out": out_path}


@app.function(image=image, gpu="H100", volumes={"/vol": volume}, timeout=50 * 60)
def evaluate(model: str, tag: str, seed: int = 0, n: int = 100, gen_seed: int = 1, data: str = "",
             max_tokens: int = 2048, temperature: float = 0.0, max_model_len: int = 16384,
             general_check: bool = False, general_in: str = "", general_out: str = "") -> dict:
    import argparse

    from groundex import general_check as gc
    from groundex.run_eval import run

    out_dir = Path("/vol/evals") / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    log = open(out_dir / "vllm.log", "a", encoding="utf-8")
    cmd = ["vllm", "serve", model, "--served-model-name", "model", "--max-model-len", str(max_model_len),
           "--config-format", "hf", "--load-format", "hf", "--tokenizer-mode", "hf",
           "--enable-auto-tool-choice", "--tool-call-parser", "mistral",
           "--gpu-memory-utilization", "0.90", "--port", "8000"]
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    metrics: dict = {"served_model": model, "gpu": "H100", "vllm": VLLM_VERSION, "vllm_cmd": " ".join(cmd)}
    try:
        _wait_healthy(proc, "http://127.0.0.1:8000/health", limit_s=25 * 60)
        metrics["vllm_startup_s"] = round(time.time() - t0)
        if n > 0 or data:
            args = argparse.Namespace(
                model="model", seed=seed, data=data, gen_seed=gen_seed, n=n, limit=0,
                base_url="http://127.0.0.1:8000/v1", api_key_env="", env_file="", seed_param="seed",
                temperature=temperature, top_p=1.0, max_tokens=max_tokens, workers=32, timeout=600.0,
                out=str(out_dir))
            t1 = time.time()
            metrics.update(run(args))
            metrics["eval_s"] = round(time.time() - t1)
        if general_check:
            t2 = time.time()
            metrics["general_check"] = gc.run("http://127.0.0.1:8000/v1", "model", "/root/data/general_check",
                                              ["gsm8k", "mmlu", "ifeval", "tools"], str(out_dir / "general"))
            metrics["general_check_s"] = round(time.time() - t2)
        if general_in:
            t3 = time.time()
            metrics.update(_general_answers(general_in, general_out, model))
            metrics["general_answers_s"] = round(time.time() - t3)
        (out_dir / "summary.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        return metrics
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
        volume.commit()


@app.function(image=score_image, volumes={"/vol": volume}, timeout=15 * 60)
def score_ifeval(tag: str) -> dict:
    from groundex.general_check import score_saved

    gdir = Path("/vol/evals") / tag / "general"
    res = score_saved("/root/data/general_check", str(gdir / "ifeval.jsonl"))
    report = json.loads((gdir / "general_check.json").read_text(encoding="utf-8"))
    report["ifeval"] = res
    (gdir / "general_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    volume.commit()
    return report


@app.local_entrypoint()
def main(model: str, tag: str, seed: int = 0, n: int = 100, gen_seed: int = 1, data: str = "",
         max_tokens: int = 2048, general_check: bool = False, general_in: str = "", general_out: str = "") -> None:
    metrics = evaluate.remote(model=model, tag=tag, seed=seed, n=n, gen_seed=gen_seed, data=data,
                              max_tokens=max_tokens, general_check=general_check, general_in=general_in,
                              general_out=general_out)
    if general_check:
        metrics["general_check"] = score_ifeval.remote(tag)
    print(json.dumps(metrics, indent=2))
