"""Cold check of the manifest's run.command (`bash groundex/scripts/train.sh`) inside the public Halo image on one H100.

The image's /workspace is Halo's own tree; groundex/configs and groundex/scripts/train.sh are placed under
/workspace/groundex, so the command runs from the repository root exactly as written. Outputs go to the Volume
(OUT=/vol/ckpt/<run>), with the wall time of the whole command in /vol/ckpt/<run>/time.json.

    modal run --detach modal_jobs/train_sh_check.py::spawn --run train-sh-check
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import modal

HALO_IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
STAGING = Path(__file__).resolve().parent.parent

app = modal.App("groundex-train-sh-check")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
image = (
    modal.Image.from_registry(HALO_IMAGE)
    .entrypoint([])
    # the same lines modal_jobs/train_sft.py adds for Modal's runtime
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
    .add_local_dir(STAGING / "configs", "/workspace/groundex/configs")
    .add_local_file(STAGING / "scripts" / "train.sh", "/workspace/groundex/scripts/train.sh")
)


@app.function(image=image, gpu="H100", volumes={"/vol": volume}, timeout=3 * 3600)
def check(run: str, extra: str = "") -> dict:
    for d in ("hf/datasets", "tmp", "halo", "ckpt"):
        Path("/vol", d).mkdir(parents=True, exist_ok=True)
    out = Path("/vol/ckpt") / run
    out.mkdir(parents=True, exist_ok=True)
    log = out / "train-sh.log"
    cmd = ["bash", "groundex/scripts/train.sh", *[x for x in extra.split() if x]]
    t0 = time.time()
    with open(log, "w", encoding="utf-8") as fh:
        fh.write(f"$ OUT={out} {' '.join(cmd)}  (cwd /workspace)\n")
        fh.flush()
        proc = subprocess.run(
            cmd, cwd="/workspace", env={**os.environ, "OUT": str(out)}, stdout=fh, stderr=subprocess.STDOUT
        )
    res = {
        "run": run,
        "command": "bash groundex/scripts/train.sh " + extra,
        "returncode": proc.returncode,
        "minutes": round((time.time() - t0) / 60, 1),
        "merged": str(out / "merged"),
        "merged_exists": (out / "merged" / "config.json").exists(),
    }
    (out / "time.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    volume.commit()
    return res


@app.local_entrypoint()
def spawn(run: str, extra: str = "") -> None:
    check.spawn(run=run, extra=extra)
    print(json.dumps({"spawned": True, "run": run}))
