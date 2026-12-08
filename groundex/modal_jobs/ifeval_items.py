"""Per-item IFEval scores (prompt-level strict accuracy, as the general check reports it) for saved general-check
replies, in a small CPU container with lm-eval (the general check's score image). Used by scripts/ablation_report.py
for paired intervals; the general check itself writes only the accuracy.

    modal run modal_jobs/ifeval_items.py --folders <general dir>,<general dir> --data-dir /root/data/general_check_large

Each folder's ifeval.jsonl(.gz) is read locally and scored remotely; the per-item scores are written beside it as
ifeval-scored.jsonl (id, score), and the accuracy is printed next to the one in that folder's general_check.json
(langdetect seeded, so a rescoring repeats exactly).
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import modal

STAGING = Path(__file__).resolve().parent.parent

app = modal.App("groundex-ifeval-items")
image = (
    modal.Image.debian_slim(python_version="3.12")
    # the general check's score image (modal_jobs/eval_vllm.py, score_image)
    .pip_install("lm-eval==0.4.9", "transformers==4.57.3", "langdetect==1.0.9", "immutabledict==4.2.1", "nltk==3.9.1")
    .run_commands("python -c \"import nltk; nltk.download('punkt'); nltk.download('punkt_tab')\"")
    .env({"PYTHONPATH": "/root/src"})
    .add_local_dir(STAGING / "data" / "general_check", "/root/data/general_check")
    .add_local_dir(STAGING / "data" / "general_check_large", "/root/data/general_check_large")
    .add_local_dir(STAGING / "groundex", "/root/src/groundex", ignore=["__pycache__", "*.pyc"])
)


@app.function(image=image, cpu=2.0, memory=4096, timeout=1800)
def score_items(rows: list[dict], data_dir: str) -> list[dict]:
    from langdetect import DetectorFactory

    from groundex.general_check import ifeval_score

    # IFEval's language checks call langdetect, which samples at random unless seeded: unseeded, two scorings of the
    # same replies can differ by an item (the general check's own accuracy was scored unseeded)
    DetectorFactory.seed = 0

    xs = {
        json.loads(x)["id"]: json.loads(x)
        for x in Path(data_dir, "ifeval.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    }
    return [{"id": r["id"], "score": ifeval_score(xs[r["id"]], r)} for r in rows]


def _read(folder: Path) -> list[dict]:
    path = folder / "ifeval.jsonl"
    if not path.exists():
        path = folder / "ifeval.jsonl.gz"
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


@app.local_entrypoint()
def main(folders: str, data_dir: str = "/root/data/general_check_large") -> None:
    for f in [Path(x) for x in folders.split(",") if x]:
        scored = score_items.remote(_read(f), data_dir)
        (f / "ifeval-scored.jsonl").write_text("".join(json.dumps(s) + "\n" for s in scored), encoding="utf-8")
        reported = json.loads((f / "general_check.json").read_text(encoding="utf-8")).get("ifeval", {})
        acc = round(sum(s["score"] for s in scored) / len(scored), 4)
        print(json.dumps({"folder": str(f), "items": len(scored), "accuracy": acc, "reported": reported}))
