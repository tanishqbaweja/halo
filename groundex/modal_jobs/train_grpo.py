"""Offline GRPO with Halo on Modal (one H100), then merge the LoRA adapter into a standalone checkpoint.

    modal run modal_jobs/train_grpo.py --config grpo-ministral3-8b-lora.yaml --run grpo-smoke \
        --model /vol/ckpt/sft-v2/merged --dataset /vol/data/grpo/gold-pilot/train.jsonl --max-steps 10 --no-merge

The config is a template: `model_name_or_path` and `dataset` are filled per run, and the filled copy is kept at
/vol/ckpt/<run>/config.yaml. Halo runs from our checkout of the competition branch, mounted over the image's copy at
/workspace (the README's way to run branch code in the 1.3.0 image), so training uses the code the repo holds.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

import modal

HALO_IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
STAGING = Path(__file__).resolve().parent.parent
FORK = STAGING.parent

app = modal.App("groundex-grpo")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
image = (
    modal.Image.from_registry(HALO_IMAGE)
    .entrypoint([])
    .run_commands("pip install --upgrade 'typing_extensions>=4.14' 'aiohttp>=3.12' 'whitehalo==1.3.0'")
    .env(
        {
            "PYTHONPATH": "/workspace",
            "CUDA_DEVICE_MAX_CONNECTIONS": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "HALO_IN_CONTAINER": "1",
            "HF_HOME": "/vol/hf",
            "HF_DATASETS_CACHE": "/vol/hf/datasets",
            "TMPDIR": "/vol/tmp",
            "HALO_DATA_ROOT": "/vol/halo",
        }
    )
    .add_local_dir(FORK / "halo", "/workspace/halo", ignore=["__pycache__", "*.pyc"])
    .add_local_dir(FORK / "scripts", "/workspace/scripts", ignore=["__pycache__", "*.pyc"])
    .add_local_dir(STAGING / "configs", "/root/configs")
)


def _run(cmd: list[str], log_path: Path) -> None:
    with open(log_path, "a", encoding="utf-8") as log:
        log.write(f"\n$ {' '.join(cmd)}\n")
        log.flush()
        proc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, cwd="/workspace")
    if proc.returncode != 0:
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(cmd)}\n{tail}")


def _adapter_dir(out: Path) -> Path:
    if (out / "adapter_config.json").exists():
        return out
    checkpoints = sorted(out.glob("checkpoint-*"), key=lambda p: int(p.name.rsplit("-", 1)[-1]))
    if not checkpoints or not (checkpoints[-1] / "adapter_config.json").exists():
        raise RuntimeError(f"no saved adapter under {out}")
    return checkpoints[-1]


def _filled_config(template: str, model: str, dataset: str, dest: Path) -> Path:
    import yaml

    cfg = yaml.safe_load(Path("/root/configs", template).read_text(encoding="utf-8"))
    cfg["model_name_or_path"] = model
    cfg["dataset"] = [dataset]
    dest.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return dest


@app.function(image=image, gpu="H100", volumes={"/vol": volume}, timeout=3 * 3600)
def train(
    config: str, run: str, model: str, dataset: str, max_steps: int = -1, merge: bool = True, extra: str = ""
) -> dict:
    for d in ("hf/datasets", "tmp", "halo", "ckpt"):
        Path("/vol", d).mkdir(parents=True, exist_ok=True)
    run_dir = Path("/vol/ckpt") / run
    run_dir.mkdir(parents=True, exist_ok=True)
    out = run_dir / "model"
    log = run_dir / "train.log"
    cfg = _filled_config(config, model, dataset, run_dir / "config.yaml")
    cmd = ["halo", "launch", "grpo/offline", str(cfg), "-n", "1", f"--output_dir={out}", "--report_to=none"]
    if max_steps > 0:
        cmd += [f"--max_steps={max_steps}", "--save_strategy=no", "--eval_strategy=no"]
    cmd += [x for x in extra.split() if x]
    t0 = time.time()
    try:
        _run(cmd, log)
        train_s = time.time() - t0
        merged = None
        if merge and max_steps <= 0:
            adapter = _adapter_dir(out)
            merged = run_dir / "merged"
            _run(["halo", "run", "merge-peft-adapters", f"--adapter_dir={adapter}", f"--output_dir={merged}"], log)
            (run_dir / "merged_from.txt").write_text(str(adapter) + "\n", encoding="utf-8")
        return {
            "run": run,
            "train_s": round(train_s),
            "total_s": round(time.time() - t0),
            "merged": str(merged) if merged else None,
            "log": str(log),
        }
    finally:
        volume.commit()


@app.local_entrypoint()
def main(
    config: str, run: str, model: str, dataset: str, max_steps: int = -1, merge: bool = True, extra: str = ""
) -> None:
    print(
        train.remote(
            config=config, run=run, model=model, dataset=dataset, max_steps=max_steps, merge=merge, extra=extra
        )
    )
