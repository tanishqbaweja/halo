"""Run the submission's eval command from a clean export of the committed code, as the judges will.

    rm -rf <export> && mkdir -p <export> && git -C <repo> archive HEAD | tar -x -C <export>
    REPRO_EXPORT_DIR=<export> modal run modal_jobs/repro_eval.py --model mistralai/Ministral-3-8B-Instruct-2512-BF16 --n 50

The export holds only what git tracks at HEAD (no local files, no caches). The job runs exactly
`bash groundex/scripts/eval.sh --model <model> --seed <seed> --n <n>` (no --out: the script's default output folder is
used) in a CUDA image with vLLM 0.32.0, the version Halo 1.3.0's vLLM image carries, with VLLM_SERVER_URL unset so the
script starts and stops vLLM itself, and reports any file the run created or changed inside the export.
With --cold the run gets an empty Hugging Face cache, so it downloads the model from the Hub without a token, as the
judges' rerun does: its minutes are the manifest's run.minutes (the model repository must be public by then).
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import time
from pathlib import Path

import modal

EXPORT = Path(os.environ.get("REPRO_EXPORT_DIR", "repro-export"))
app = modal.App("groundex-repro")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
image = (
    modal.Image.from_registry("nvidia/cuda:13.0.2-devel-ubuntu24.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install("vllm==0.32.0")
    .env({"HF_HOME": "/vol/hf", "CUDA_HOME": "/usr/local/cuda", "VLLM_LOGGING_LEVEL": "WARNING"})
    .add_local_dir(EXPORT, "/root/repo")
)


def _tree(root: str) -> dict[str, tuple[int, int]]:
    """(size, mtime) of every file under root."""
    out = {}
    for p in Path(root).rglob("*"):
        if p.is_file():
            st = p.stat()
            out[str(p.relative_to(root))] = (st.st_size, int(st.st_mtime))
    return out


@app.function(image=image, gpu="H100", volumes={"/vol": volume}, timeout=60 * 60)
def repro(model: str, seed: int = 0, n: int = 50, cold: bool = False) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN"))}
    if cold:
        env["HF_HOME"] = tempfile.mkdtemp(prefix="hf-cold-", dir="/tmp")  # empty cache: the model comes from the Hub
    before = _tree("/root/repo")
    t0 = time.time()
    cmd = [
        "bash",
        "groundex/scripts/eval.sh",
        "--model",
        model,
        "--seed",
        str(seed),
        "--n",
        str(n),
    ]
    proc = subprocess.run(cmd, cwd="/root/repo", capture_output=True, text=True, env=env)
    minutes = round((time.time() - t0) / 60, 1)
    after = _tree("/root/repo")
    changed = sorted(k for k in after if before.get(k) != after[k]) + sorted(k for k in before if k not in after)
    outputs = sorted(str(p) for p in Path(env.get("TMPDIR", "/tmp"), "groundex-eval").glob("*/*"))
    tail = (proc.stdout or "")[-3000:]
    err = (proc.stderr or "")[-2000:]
    return {
        "command": " ".join(cmd),
        "cold_cache": cold,
        "exit": proc.returncode,
        "minutes": minutes,
        "files_changed_in_repo": changed[:20],
        "outputs": outputs[:20],
        "stdout_tail": tail,
        "stderr_tail": err if proc.returncode else "",
    }


@app.local_entrypoint()
def main(model: str, seed: int = 0, n: int = 50, cold: bool = False) -> None:
    import json

    print(json.dumps(repro.remote(model=model, seed=seed, n=n, cold=cold), indent=1))
