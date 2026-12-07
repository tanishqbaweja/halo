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
    .env(
        {
            "HF_HOME": "/vol/hf",
            "PYTHONPATH": "/root/src",
            "VLLM_LOGGING_LEVEL": "WARNING",
            "CUDA_HOME": "/usr/local/cuda",
        }
    )
    .add_local_dir(STAGING / "data" / "general_check", "/root/data/general_check")
    .add_local_dir(STAGING / "data" / "general_check_large", "/root/data/general_check_large")
    .add_local_dir(STAGING / "data" / "baselines", "/root/data/baselines")
    .add_local_dir(STAGING / "groundex", "/root/src/groundex", ignore=["__pycache__", "*.pyc"])
)
score_image = (
    modal.Image.debian_slim(python_version="3.12")
    # lm-eval 0.4.9 imports transformers.AutoModelForVision2Seq, which transformers 5 removed
    .pip_install("lm-eval==0.4.9", "transformers==4.57.3", "langdetect==1.0.9", "immutabledict==4.2.1", "nltk==3.9.1")
    .run_commands("python -c \"import nltk; nltk.download('punkt'); nltk.download('punkt_tab')\"")
    .env({"PYTHONPATH": "/root/src"})
    .add_local_dir(STAGING / "data" / "general_check", "/root/data/general_check")
    .add_local_dir(STAGING / "data" / "general_check_large", "/root/data/general_check_large")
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
        futs = {
            pool.submit(
                client.complete,
                prompt_messages(p["prompt"]),
                "model",
                temperature=0.15,
                top_p=1.0,
                max_tokens=1024,
                seed=0,
            ): p
            for p in prompts
        }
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


@app.function(image=image, gpu="H100", volumes={"/vol": volume}, timeout=90 * 60)
def evaluate(
    model: str,
    tag: str,
    seed: int = 0,
    n: int = 100,
    gen_seed: int = 1,
    data: str = "",
    max_tokens: int = 2048,
    temperature: float = 0.0,
    max_model_len: int = 16384,
    general_check: bool = False,
    general_in: str = "",
    general_out: str = "",
    also_data: str = "",
    general_data: str = "/root/data/general_check",
    general_system: str = "default",
    tokenizer_mode: str = "hf",
    tokenizer: str = "",
) -> dict:
    import argparse

    from groundex import general_check as gc
    from groundex.run_eval import run

    out_dir = Path("/vol/evals") / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    log = open(out_dir / "vllm.log", "a", encoding="utf-8")  # noqa: SIM115  (the vLLM server's output while it runs)
    cmd = _vllm_cmd(model, max_model_len, tokenizer_mode, tokenizer)
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    metrics: dict = {"served_model": model, "gpu": "H100", "vllm": VLLM_VERSION, "vllm_cmd": " ".join(cmd)}
    try:
        _wait_healthy(proc, "http://127.0.0.1:8000/health", limit_s=25 * 60)
        metrics["vllm_startup_s"] = round(time.time() - t0)
        if n > 0 or data:
            args = argparse.Namespace(
                model="model",
                seed=seed,
                data=data,
                gen_seed=gen_seed,
                n=n,
                limit=0,
                base_url="http://127.0.0.1:8000/v1",
                api_key_env="",
                env_file="",
                seed_param="seed",
                temperature=temperature,
                top_p=1.0,
                max_tokens=max_tokens,
                workers=32,
                timeout=600.0,
                out=str(out_dir),
            )
            t1 = time.time()
            metrics.update(run(args))
            metrics["eval_s"] = round(time.time() - t1)
        # more item files on the same server (one vLLM start): each scored into <tag>/<name>/. An entry is a path,
        # optionally with options after '::': name=<sub-folder>, shots=<k>, shots_file=<path>, guided (baselines)
        for spec in [x for x in also_data.split(",") if x]:
            extra, *opts = spec.split("::")
            o = dict(x.split("=", 1) if "=" in x else (x, "1") for x in opts)
            sub = out_dir / o.get("name", Path(extra).stem)
            sub.mkdir(parents=True, exist_ok=True)
            args = argparse.Namespace(
                model="model",
                model_id=model,
                shots=int(o.get("shots", 0)),
                shots_file=o.get("shots_file", ""),
                guided="guided" in o,
                seed=seed,
                data=extra,
                gen_seed=gen_seed,
                n=0,
                limit=0,
                base_url="http://127.0.0.1:8000/v1",
                api_key_env="",
                env_file="",
                seed_param="seed",
                temperature=temperature,
                top_p=1.0,
                max_tokens=max_tokens,
                workers=32,
                timeout=600.0,
                out=str(sub),
            )
            t1 = time.time()
            res = run(args)
            res["eval_s"] = round(time.time() - t1)
            metrics.setdefault("also", {})[sub.name] = res
            volume.commit()
        if general_check:
            # one or more system-prompt choices (comma-separated); the first writes to general/ as before, the others
            # to general-<choice>/
            for i, system in enumerate(general_system.split(",")):
                t2 = time.time()
                key = "general_check" if i == 0 else f"general_check_{system}"
                metrics[key] = gc.run(
                    "http://127.0.0.1:8000/v1",
                    "model",
                    general_data,
                    ["gsm8k", "mmlu", "ifeval", "tools"],
                    str(out_dir / ("general" if i == 0 else f"general-{system}")),
                    system=system,
                )
                metrics[key + "_s"] = round(time.time() - t2)
                volume.commit()
        if general_in:
            t3 = time.time()
            metrics.update(_general_answers(general_in, general_out, model))
            metrics["general_answers_s"] = round(time.time() - t3)
        (out_dir / "summary.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        return metrics
    finally:
        _stop(proc)
        log.close()
        volume.commit()


def _vllm_cmd(model: str, max_model_len: int, tokenizer_mode: str = "hf", tokenizer: str = "") -> list[str]:
    """The serving command every reported number used (tokenizer_mode hf). tokenizer_mode mistral, with a tokenizer
    repository that has tekken.json (the base model's: fine-tuning left the vocabulary unchanged), serves the same
    weights through mistral_common's chat format instead of the Hugging Face chat template."""
    extra = ["--tokenizer", tokenizer] if tokenizer else []
    if tokenizer_mode == "mistral":  # text only: skip the image-processor profiling that mistral mode trips over
        extra += ["--limit-mm-per-prompt", '{"image": 0}']
    return [
        "vllm",
        "serve",
        model,
        "--served-model-name",
        "model",
        "--max-model-len",
        str(max_model_len),
        "--config-format",
        "hf",
        "--load-format",
        "hf",
        "--tokenizer-mode",
        tokenizer_mode,
        *extra,
        "--enable-auto-tool-choice",
        "--tool-call-parser",
        "mistral",
        "--gpu-memory-utilization",
        "0.90",
        "--port",
        "8000",
    ]


def _stop(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=60)
    except subprocess.TimeoutExpired:
        proc.kill()


@app.function(image=image, gpu="H100", volumes={"/vol": volume}, timeout=90 * 60)
def sample(
    model: str,
    tag: str,
    split: str = "train",
    gen_seed: int = 400,
    n: int = 25,
    start: int = 0,
    k: int = 8,
    temperatures: str = "1.0",
    top_p: float = 1.0,
    max_tokens: int = 2048,
    seed: int = 0,
    max_model_len: int = 16384,
    profile: str = "standard",
) -> dict:
    """k replies per generated item at each temperature, for offline GRPO; items, samples and a summary (reward
    spread by the deterministic scorer) go to /vol/samples/<tag>/."""
    from groundex.client import ChatClient
    from groundex.generate import generate
    from groundex.rl import reward
    from groundex.sample import sample_items

    out_dir = Path("/vol/samples") / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    items = generate(split, gen_seed, n, start, profile=profile)
    (out_dir / "items.jsonl").write_text(
        "".join(json.dumps(it, ensure_ascii=False) + "\n" for it in items), encoding="utf-8"
    )
    log = open(out_dir / "vllm.log", "a", encoding="utf-8")  # noqa: SIM115  (the vLLM server's output while it runs)
    cmd = _vllm_cmd(model, max_model_len)
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    summary: dict = {
        "model": model,
        "split": split,
        "profile": profile,
        "gen_seed": gen_seed,
        "n": n,
        "start": start,
        "k": k,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "seed": seed,
        "vllm": VLLM_VERSION,
        "runs": {},
    }
    try:
        _wait_healthy(proc, "http://127.0.0.1:8000/health", limit_s=25 * 60)
        summary["vllm_startup_s"] = round(time.time() - t0)
        client = ChatClient("http://127.0.0.1:8000/v1", None, timeout=900.0)
        by_id = {it["id"]: it for it in items}
        for temp in [float(t) for t in temperatures.split(",")]:
            t1 = time.time()
            samples = sample_items(client, items, "model", k, temp, top_p, max_tokens, seed)
            name = f"samples-t{temp:g}.jsonl"
            (out_dir / name).write_text(
                "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in samples), encoding="utf-8"
            )
            # as the row builder sees them: unfinished replies (null) are left out, not scored 0
            rewards = [[reward(by_id[x["id"]], c) for c in x["completions"] if c is not None] for x in samples]
            flat = [r for rs in rewards for r in rs]
            summary["runs"][name] = {
                "temperature": temp,
                "seconds": round(time.time() - t1),
                "completions": len(flat),
                "unfinished": sum(c is None for x in samples for c in x["completions"]),
                "mean_reward": round(sum(flat) / max(len(flat), 1), 4),
                "perfect_share": round(sum(r == 1.0 for r in flat) / max(len(flat), 1), 4),
                "groups_with_spread": sum(len(rs) > 1 and max(rs) - min(rs) > 1e-6 for rs in rewards),
                "groups": len(rewards),
            }
            volume.commit()
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary
    finally:
        _stop(proc)
        log.close()
        volume.commit()


@app.function(image=score_image, volumes={"/vol": volume}, timeout=15 * 60)
def score_ifeval(tag: str, data_dir: str = "/root/data/general_check", sub: str = "general") -> dict:
    from groundex.general_check import score_saved

    gdir = Path("/vol/evals") / tag / sub
    res = score_saved(data_dir, str(gdir / "ifeval.jsonl"))
    report = json.loads((gdir / "general_check.json").read_text(encoding="utf-8"))
    report["ifeval"] = res
    (gdir / "general_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    volume.commit()
    return report


@app.local_entrypoint()
def main(
    model: str,
    tag: str,
    seed: int = 0,
    n: int = 100,
    gen_seed: int = 1,
    data: str = "",
    max_tokens: int = 2048,
    general_check: bool = False,
    general_in: str = "",
    general_out: str = "",
    also_data: str = "",
    general_data: str = "/root/data/general_check",
    general_system: str = "default",
    tokenizer_mode: str = "hf",
    tokenizer: str = "",
) -> None:
    metrics = evaluate.remote(
        model=model,
        tag=tag,
        seed=seed,
        n=n,
        gen_seed=gen_seed,
        data=data,
        max_tokens=max_tokens,
        general_check=general_check,
        general_in=general_in,
        general_out=general_out,
        also_data=also_data,
        general_data=general_data,
        general_system=general_system,
        tokenizer_mode=tokenizer_mode,
        tokenizer=tokenizer,
    )
    if general_check:
        for i, system in enumerate(general_system.split(",")):
            key = "general_check" if i == 0 else f"general_check_{system}"
            metrics[key] = score_ifeval.remote(tag, general_data, "general" if i == 0 else f"general-{system}")
    print(json.dumps(metrics, indent=2))


@app.local_entrypoint()
def spawn(model: str, tag: str, n: int = 0, also_data: str = "", max_tokens: int = 2048) -> None:
    """Start an evaluation and return at once: with `modal run --detach`, the app keeps running until it finishes, with
    no local process to keep alive. Results land in /vol/evals/<tag>/ (summary.json, per-set replies and metrics)."""
    evaluate.spawn(model=model, tag=tag, n=n, also_data=also_data, max_tokens=max_tokens)
    print(json.dumps({"spawned": True, "tag": tag}))  # not the call id: it looks like a Firecrawl key to secret scans


@app.local_entrypoint()
def run_sample(
    model: str,
    tag: str,
    split: str = "train",
    gen_seed: int = 400,
    n: int = 25,
    start: int = 0,
    k: int = 8,
    temperatures: str = "1.0",
    top_p: float = 1.0,
    max_tokens: int = 2048,
    seed: int = 0,
    profile: str = "standard",
) -> None:
    print(
        json.dumps(
            sample.remote(
                model=model,
                tag=tag,
                split=split,
                gen_seed=gen_seed,
                n=n,
                start=start,
                k=k,
                temperatures=temperatures,
                top_p=top_p,
                max_tokens=max_tokens,
                seed=seed,
                profile=profile,
            ),
            indent=2,
        )
    )
