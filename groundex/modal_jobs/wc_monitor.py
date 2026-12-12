"""White Circle as a training monitor (results/EXPERIMENTS.md, 20261209-wc-monitor): every saved checkpoint of the
study's arms A and B3 answers the same 500 probe items, served by vLLM with the SFT v2 start as the base and each
checkpoint as a LoRA adapter, with the eval's decoding settings (greedy, 2,048 output tokens, 16,384-token window).

    modal run modal_jobs/wc_monitor.py::check --tag wc-monitor        # the start + the study's own arm-A adapter
    modal run --detach modal_jobs/wc_monitor.py::spawn --tag wc-monitor
    modal volume get groundex /evals/wc-monitor <local dir>
    modal run --detach modal_jobs/wc_monitor.py::earlystop --tag wc-earlystop   # 20261211-wc-earlystop
    modal run --detach modal_jobs/wc_monitor.py::prospective_sample              # 20261212-wc-earlystop-prospective
    modal run --detach modal_jobs/wc_monitor.py::prospective_test --steps <kept>,340

`earlystop` serves the start with B3 and A at the step White Circle's early-stop rule keeps (EARLYSTOP_STEP) and
evaluates them on eval seeds 4-6 and the 22 specimen forms; replies and metrics go to /vol/evals/<tag>/<set>/<name>/.
`prospective_sample` does for the fresh B3 retrain at training seed 2026 (PROSPECTIVE; names b3p-34 ... b3p-340) what
`spawn` did for the seed-42 retrains; `prospective_test` serves the start with the named b3p checkpoints on eval seeds
4-6 (20261212-wc-earlystop-prospective: the rule is fixed before the run, the kept step comes from
scripts/wc_prospective.py).

The probe subset is every 8th item of /vol/data/eval/probe-s900-s901-n4000.jsonl in file order, written to
/vol/evals/<tag>/items.jsonl. Each model's replies and metrics go to /vol/evals/<tag>/<name>/ (names: start, a-34 ...
a-340, b3-34 ... b3-340, check-a-340), its run summary to /vol/evals/<tag>/summary-<part>.json.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import subprocess
import time
import urllib.request
from pathlib import Path

import modal

VLLM_VERSION = "0.32.0"
STAGING = Path(__file__).resolve().parent.parent
BASE = "/vol/ckpt/sft-v2/merged"  # the study's start: arms A and B3 train a fresh LoRA on it
PROBE = "/vol/data/eval/probe-s900-s901-n4000.jsonl"
EVERY = 8
STEPS = list(range(34, 341, 34))  # save_steps 34 over the arms' 340 steps
RUNS = {"a": "/vol/ckpt/grpo-a-mon-s42/model", "b3": "/vol/ckpt/grpo-b3-mon-s42/model"}
CHECK = {"check-a-340": "/vol/ckpt/grpo-a-r1k-s42/model/checkpoint-340"}  # the study's own arm-A adapter
# 20261211-wc-earlystop: the last checkpoint before White Circle's missed-field flag rate passed twice the start's
EARLYSTOP_STEP = 238
# 20261212-wc-earlystop-prospective: B3 retrained at training seed 2026 with an adapter every 34 steps
PROSPECTIVE = "/vol/ckpt/grpo-b3-mon-s2026/model"
UNTOUCHED = {
    "eval-s4": "/vol/data/eval/eval-s4-n500.jsonl",
    "eval-s5": "/vol/data/eval/eval-s5-n500.jsonl",
    "eval-s6": "/vol/data/eval/eval-s6-n500.jsonl",
    "real-v2": "/vol/data/eval/real-v2.jsonl",  # secondary: the study and the checkpoint choice used it
}

app = modal.App("groundex-wc-monitor")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
image = (
    # the eval's image (modal_jobs/eval_vllm.py): CUDA 13.0.2 devel base, Python 3.12, vLLM 0.32.0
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


def _adapters(part: str) -> dict[str, str]:
    if part == "check":
        return dict(CHECK)
    if part == "prospective":
        return {f"b3p-{step}": f"{PROSPECTIVE}/checkpoint-{step}" for step in STEPS}
    return {f"{arm}-{step}": f"{root}/checkpoint-{step}" for arm, root in RUNS.items() for step in STEPS}


def _subset(out_dir: Path) -> Path:
    lines = [x for x in Path(PROBE).read_text(encoding="utf-8").splitlines() if x.strip()]
    chosen = lines[::EVERY]
    path = out_dir / "items.jsonl"
    path.write_text("".join(x + "\n" for x in chosen), encoding="utf-8")
    return path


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


def _vllm_cmd(adapters: dict[str, str]) -> list[str]:
    """The eval's serving command (modal_jobs/eval_vllm.py) plus vLLM's LoRA options; the base answers as `model`."""
    cmd = [
        "vllm",
        "serve",
        BASE,
        "--served-model-name",
        "model",
        "--max-model-len",
        "16384",
        "--config-format",
        "hf",
        "--load-format",
        "hf",
        "--tokenizer-mode",
        "hf",
        "--enable-auto-tool-choice",
        "--tool-call-parser",
        "mistral",
        "--gpu-memory-utilization",
        "0.90",
        "--port",
        "8000",
        "--enable-lora",
        "--max-lora-rank",
        "32",
        "--max-loras",
        "4",
        "--max-cpu-loras",
        str(max(4, len(adapters))),
    ]
    if adapters:
        cmd += ["--lora-modules", *[f"{name}={path}" for name, path in adapters.items()]]
    return cmd


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _one(name: str, model_id: str, items: Path, out_dir: Path) -> dict:
    from groundex.run_eval import run

    args = argparse.Namespace(
        model=name,  # the served name: `model` for the base, else the adapter's name
        model_id=model_id,
        shots=0,
        shots_file="",
        guided=False,
        seed=0,
        data=str(items),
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
        workers=32,
        timeout=600.0,
        out=str(out_dir / name),
    )
    t0 = time.time()
    res = run(args)
    res["eval_s"] = round(time.time() - t0)
    return res


@app.function(image=image, gpu="H100", volumes={"/vol": volume}, timeout=150 * 60)
def sample(tag: str, part: str = "all") -> dict:
    """`part`: check (the start and the study's own arm-A adapter, to check the adapter route) or all (the start and
    every monitor checkpoint of both arms)."""
    volume.reload()
    out_dir = Path("/vol/evals") / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    items = _subset(out_dir)
    adapters = _adapters(part)
    missing = [p for p in adapters.values() if not (Path(p) / "adapter_config.json").exists()]
    if missing:
        raise RuntimeError(f"adapters not found: {missing}")
    log = open(out_dir / f"vllm-{part}.log", "a", encoding="utf-8")  # noqa: SIM115
    cmd = _vllm_cmd(adapters)
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    summary: dict = {
        "tag": tag,
        "part": part,
        "base": BASE,
        "adapters": adapters,
        "items": str(items),
        "items_sha256": _sha256(items),
        "n_items": sum(1 for x in items.read_text(encoding="utf-8").splitlines() if x.strip()),
        "every": EVERY,
        "gpu": "H100",
        "vllm": VLLM_VERSION,
        "vllm_cmd": " ".join(cmd),
    }
    try:
        _wait_healthy(proc, "http://127.0.0.1:8000/health", limit_s=25 * 60)
        summary["vllm_startup_s"] = round(time.time() - t0)
        jobs = {"start": BASE, **adapters}
        results: dict = {}
        # four models at a time (vLLM batches requests across up to --max-loras adapters)
        with cf.ThreadPoolExecutor(4) as pool:
            futs = {
                pool.submit(_one, "model" if name == "start" else name, path, items, out_dir): name
                for name, path in jobs.items()
            }
            for fut in cf.as_completed(futs):
                name = futs[fut]
                res = fut.result()
                results[name] = {k: res[k] for k in res if k not in ("settings",)}
                volume.commit()
        # the start was asked as `model`: its folder is renamed to `start`
        src, dst = out_dir / "model", out_dir / "start"
        if src.exists():
            if dst.exists():
                subprocess.run(["rm", "-rf", str(dst)], check=True)
            src.rename(dst)
        summary["results"] = results
        summary["total_s"] = round(time.time() - t0)
        (out_dir / f"summary-{part}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
        volume.commit()


@app.function(image=image, gpu="H100", volumes={"/vol": volume}, timeout=150 * 60)
def untouched(tag: str, adapters: dict[str, str] | None = None, sets: list[str] | None = None) -> dict:
    """The start and some adapters on UNTOUCHED, or on the named sets of it. By default the adapters are B3 at
    EARLYSTOP_STEP (the early-stop rule's pick) and A at the same step."""
    volume.reload()
    out_dir = Path("/vol/evals") / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    if adapters is None:
        adapters = {f"{arm}-{EARLYSTOP_STEP}": f"{RUNS[arm]}/checkpoint-{EARLYSTOP_STEP}" for arm in ("b3", "a")}
    chosen = {k: v for k, v in UNTOUCHED.items() if sets is None or k in sets}
    missing = [p for p in adapters.values() if not (Path(p) / "adapter_config.json").exists()]
    missing += [p for p in chosen.values() if not Path(p).exists()]
    if missing:
        raise RuntimeError(f"not found: {missing}")
    log = open(out_dir / "vllm.log", "a", encoding="utf-8")  # noqa: SIM115
    cmd = _vllm_cmd(adapters)
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    summary: dict = {
        "tag": tag,
        "base": BASE,
        "adapters": adapters,
        "sets": {name: {"items": path, "items_sha256": _sha256(Path(path))} for name, path in chosen.items()},
        "gpu": "H100",
        "vllm": VLLM_VERSION,
        "vllm_cmd": " ".join(cmd),
    }
    try:
        _wait_healthy(proc, "http://127.0.0.1:8000/health", limit_s=25 * 60)
        summary["vllm_startup_s"] = round(time.time() - t0)
        models = {"start": BASE, **adapters}
        results: dict = {}
        with cf.ThreadPoolExecutor(4) as pool:
            futs = {
                pool.submit(_one, "model" if name == "start" else name, path, Path(items), out_dir / set_name): (
                    set_name,
                    name,
                )
                for set_name, items in chosen.items()
                for name, path in models.items()
            }
            for fut in cf.as_completed(futs):
                set_name, name = futs[fut]
                res = fut.result()
                results.setdefault(set_name, {})[name] = {k: res[k] for k in res if k not in ("settings",)}
                volume.commit()
        for set_name in chosen:  # the start was asked as `model`: its folder is renamed to `start`
            src, dst = out_dir / set_name / "model", out_dir / set_name / "start"
            if src.exists() and not dst.exists():
                src.rename(dst)
        summary["results"] = results
        summary["total_s"] = round(time.time() - t0)
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
        volume.commit()


@app.local_entrypoint()
def earlystop(tag: str = "wc-earlystop") -> None:
    print(json.dumps(untouched.remote(tag=tag), indent=1)[:3000])


@app.local_entrypoint()
def prospective_sample(tag: str = "wc-earlystop-prospective") -> None:
    print(json.dumps(sample.remote(tag=tag, part="prospective"), indent=1)[:4000])


@app.local_entrypoint()
def prospective_test(steps: str, tag: str = "wc-earlystop-prospective-test") -> None:
    adapters = {f"b3p-{int(s)}": f"{PROSPECTIVE}/checkpoint-{int(s)}" for s in steps.split(",")}
    res = untouched.remote(tag=tag, adapters=adapters, sets=["eval-s4", "eval-s5", "eval-s6"])
    print(json.dumps(res, indent=1)[:4000])


@app.local_entrypoint()
def check(tag: str = "wc-monitor") -> None:
    print(json.dumps(sample.remote(tag=tag, part="check"), indent=1)[:4000])


@app.local_entrypoint()
def spawn(tag: str = "wc-monitor") -> None:
    sample.spawn(tag=tag, part="all")
    print(json.dumps({"spawned": True, "tag": tag}))  # not the call id: it looks like a Firecrawl key to secret scans
