"""Training files for the data ablations (results/EXPERIMENTS.md, 20261209-ablations), cut from the published
training file (trebell/groundex-data, sft/train.jsonl, 6,748 rows):

    python scripts/build_ablation_data.py --train <sft/train.jsonl> --out-dir <dir>

no-rw: without the 841 rewrites made with Nebius Token Factory (ids ending in -rw), 5,907 rows; no-gen: without the
907 general rows (607 UltraChat prompts and 300 GSM8K train questions, answered by the base model through the Mistral
API; every row whose source is not groundex), 5,841 rows. Every other row is kept, in the file's order, byte for byte.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

PUBLISHED_ROWS = 6748


def kind(line: bytes) -> str:
    row = json.loads(line)
    if row["id"].endswith("-rw"):
        return "rewrite"
    if not row["source"].startswith("groundex"):
        return "general"
    return "generated"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--train", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args(argv)
    lines = [x for x in Path(args.train).read_bytes().splitlines(keepends=True) if x.strip()]
    if len(lines) != PUBLISHED_ROWS:
        raise SystemExit(f"expected the published {PUBLISHED_ROWS} rows, found {len(lines)}")
    kinds = [kind(x) for x in lines]
    report = {"source_sha256": hashlib.sha256(Path(args.train).read_bytes()).hexdigest(), "rows": {}}
    for k in ("generated", "rewrite", "general"):
        report["rows"][k] = kinds.count(k)
    for name, drop in (("no-rw", "rewrite"), ("no-gen", "general")):
        kept = b"".join(x for x, k in zip(lines, kinds, strict=True) if k != drop)
        out = Path(args.out_dir) / name / "train.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(kept)
        report[name] = {"rows": sum(k != drop for k in kinds), "sha256": hashlib.sha256(kept).hexdigest()}
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
