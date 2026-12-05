"""Upload a merged checkpoint from the Volume to a Hugging Face model repository (private unless --public).

    modal run modal_jobs/publish_hf.py --run sft-v3 --repo-id <owner>/<name> --card cards/MODEL_CARD.md

Needs the Modal secret `groundex-hf` holding HF_TOKEN (write). The repository is created private; --public flips it,
and only the participant decides that. The model card is uploaded as README.md.
"""

from __future__ import annotations

from pathlib import Path

import modal

STAGING = Path(__file__).resolve().parent.parent
app = modal.App("groundex-publish")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
image = modal.Image.debian_slim(python_version="3.12").pip_install("huggingface_hub>=0.34")


@app.function(
    image=image,
    volumes={"/vol": volume},
    secrets=[modal.Secret.from_name("groundex-hf")],
    timeout=2 * 3600,
    cpu=4.0,
    memory=8192,
)
def upload_model(run: str, repo_id: str, card: str, public: bool = False) -> dict:
    import os

    from huggingface_hub import HfApi

    api = HfApi(token=os.environ["HF_TOKEN"])
    api.create_repo(repo_id, repo_type="model", private=not public, exist_ok=True)
    folder = Path("/vol/ckpt") / run / "merged"
    api.upload_folder(
        folder_path=str(folder),
        repo_id=repo_id,
        repo_type="model",
        commit_message=f"Upload {run} (merged LoRA on Ministral 3 8B)",
    )
    api.upload_file(
        path_or_fileobj=card.encode("utf-8"),
        path_in_repo="README.md",
        repo_id=repo_id,
        repo_type="model",
        commit_message="Model card",
    )
    if public:
        api.update_repo_settings(repo_id, private=False)
    info = api.model_info(repo_id)
    return {"repo_id": repo_id, "private": info.private, "files": len(info.siblings or [])}


@app.local_entrypoint()
def main(run: str, repo_id: str, card: str, public: bool = False) -> None:
    text = (STAGING / card).read_text(encoding="utf-8")
    print(upload_model.remote(run=run, repo_id=repo_id, card=text, public=public))
