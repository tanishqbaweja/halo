"""Upload the release folder (SFT data, eval sets, real documents, White Circle study rows) to a Hugging Face dataset
repository, private unless --public (the participant decides that).

    python scripts/publish_dataset.py --folder <release dir> --repo-id <owner>/groundex-data --card cards/DATASET_CARD.md \
        --env ../../.env

HF_TOKEN (write) is read from the .env file and never printed. The dataset card is uploaded as README.md.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from huggingface_hub import HfApi

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from groundex.client import load_env  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--folder", required=True)
    ap.add_argument("--repo-id", required=True)
    ap.add_argument("--card", required=True)
    ap.add_argument("--env", default="")
    ap.add_argument("--public", action="store_true")
    args = ap.parse_args()
    load_env(args.env)
    api = HfApi(token=os.environ["HF_TOKEN"])
    api.create_repo(args.repo_id, repo_type="dataset", private=not args.public, exist_ok=True)
    api.upload_folder(
        folder_path=args.folder,
        repo_id=args.repo_id,
        repo_type="dataset",
        commit_message="Grounded-extraction data: SFT rows, eval sets, real documents, study rows",
    )
    api.upload_file(
        path_or_fileobj=Path(args.card).read_bytes(),
        path_in_repo="README.md",
        repo_id=args.repo_id,
        repo_type="dataset",
        commit_message="Dataset card",
    )
    if args.public:
        api.update_repo_settings(args.repo_id, private=False, repo_type="dataset")
    info = api.dataset_info(args.repo_id)
    print({"repo_id": args.repo_id, "private": info.private, "files": len(info.siblings or [])})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
