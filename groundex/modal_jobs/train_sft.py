"""Train with Halo SFT on Modal (one H100), then merge the LoRA adapter into a standalone checkpoint.

    modal run modal_jobs/train_sft.py --config sft-ministral3-8b-lora.yaml --run sft-smoke --max-steps 10 --no-merge

The config's `dataset` points at JSONL files on the `groundex` Volume (upload with `modal volume put`). Everything
the run writes stays on the Volume: /vol/ckpt/<run>/model (adapter), /merged, and train.log.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

import modal

HALO_IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
STAGING = Path(__file__).resolve().parent.parent

app = modal.App("groundex-sft")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
image = (
    modal.Image.from_registry(HALO_IMAGE)
    .entrypoint([])
    .run_commands("pip install --upgrade 'typing_extensions>=4.14' 'aiohttp>=3.12' 'whitehalo==1.3.0'")
    .env({
        "PYTHONPATH": "/workspace", "CUDA_DEVICE_MAX_CONNECTIONS": "1",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True", "HALO_IN_CONTAINER": "1",
        "HF_HOME": "/vol/hf", "HF_DATASETS_CACHE": "/vol/hf/datasets", "TMPDIR": "/vol/tmp", "HALO_DATA_ROOT": "/vol/halo",
    })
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


@app.function(image=image, gpu="H100", volumes={"/vol": volume}, timeout=3 * 3600)
def train(config: str, run: str, max_steps: int = -1, merge: bool = True, extra: str = "") -> dict:
    for d in ("hf/datasets", "tmp", "halo", "ckpt"):
        Path("/vol", d).mkdir(parents=True, exist_ok=True)
    run_dir = Path("/vol/ckpt") / run
    run_dir.mkdir(parents=True, exist_ok=True)
    out = run_dir / "model"  # Halo refuses a non-empty output_dir, so the log lives beside it, not in it
    log = run_dir / "train.log"
    cmd = ["halo", "launch", "sft", f"/root/configs/{config}", "-n", "1",
           f"--output_dir={out}", "--report_to=none"]
    if max_steps > 0:
        cmd += [f"--max_steps={max_steps}", "--save_strategy=no", "--eval_strategy=no"]
    cmd += [x for x in extra.split() if x]
    t0 = time.time()
    try:
        _run(cmd, log)
        train_s = time.time() - t0
        merged = None
        if merge and max_steps <= 0:
            merged = run_dir / "merged"
            _run(["halo", "run", "merge-peft-adapters", f"--adapter_dir={out}", f"--output_dir={merged}"], log)
        return {"run": run, "train_s": round(train_s), "total_s": round(time.time() - t0),
                "merged": str(merged) if merged else None, "log": str(log)}
    finally:
        volume.commit()


@app.local_entrypoint()
def main(config: str, run: str, max_steps: int = -1, merge: bool = True, extra: str = "") -> None:
    print(train.remote(config=config, run=run, max_steps=max_steps, merge=merge, extra=extra))
