"""Data ablations (results/EXPERIMENTS.md, 20261209-ablations): the released recipe without the Token Factory rewrites
(no-rw) and without the general rows (no-gen), against the released model, with the seed-7 retrain as the yardstick.

    python scripts/ablation_report.py --set seed4=<items> --set real=<items> --set sroie=<items> \
        --run base:seed4=<replies> ... --run no-gen:sroie=<replies> \
        --general base=<general dir> --general groundex=<dir> --general seed7=<dir> --general no-rw=<dir> \
        --general no-gen=<dir> --out results/ablations.json

Models: base, groundex (the released model), seed7 (the full recipe at training seed 7), no-rw, no-gen. Item sets are
scored with groundex.secondary (the paired document bootstrap: 10,000 resamples, numpy seed 7); the general check's
per-item scores come from each run's general/ folder (gsm8k, mmlu, tools: `score` per line; ifeval: the per-item
file `ifeval-scored.jsonl` written by modal_jobs/ifeval_items.py), bootstrapped over items the same way.

The reading rule was fixed before training: a component measurably matters on a set only if removing it moves a
primary metric by more than the seed-7 retrain's distance from the released model on that metric, and the 95% CI of
the difference excludes 0.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.secondary import BOOTSTRAP, compare, load_rows, score_run, summarise  # noqa: E402

PRIMARY = {
    "seed4": ["strict_doc_exact"],
    "real": ["strict_doc_exact", "value_f1"],
    "sroie": ["value_f1", "value_doc_exact"],
}
BENCHMARKS = ["gsm8k", "mmlu", "ifeval", "tools"]
COMPONENTS = {"no-rw": "the 841 Token Factory rewrites", "no-gen": "the 907 general rows"}


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists() and path.with_name(path.name + ".gz").exists():
        path = path.with_name(path.name + ".gz")
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def general_scores(folder: Path) -> dict[str, dict[str, float]]:
    """benchmark -> item id -> score (0/1) from a general-check folder."""
    out: dict[str, dict[str, float]] = {}
    for b in ("gsm8k", "mmlu", "tools"):
        out[b] = {r["id"]: float(r["score"]) for r in _jsonl(folder / f"{b}.jsonl")}
    out["ifeval"] = {r["id"]: float(r["score"]) for r in _jsonl(folder / "ifeval-scored.jsonl")}
    return out


def paired_bootstrap(a: np.ndarray, b: np.ndarray, rng: np.random.Generator) -> list[float]:
    """95% CI of mean(a) - mean(b) over items resampled in pairs."""
    n = len(a)
    idx = rng.integers(0, n, size=(BOOTSTRAP, n))
    d = a[idx].mean(axis=1) - b[idx].mean(axis=1)
    return [round(float(np.percentile(d, 2.5)), 4), round(float(np.percentile(d, 97.5)), 4)]


def general_section(folders: dict[str, str], rng: np.random.Generator) -> dict[str, Any]:
    scores = {m: general_scores(Path(p)) for m, p in folders.items()}
    out: dict[str, Any] = {"accuracy": {}, "differences": {}}
    for b in BENCHMARKS:
        ids = sorted(set.intersection(*(set(scores[m][b]) for m in scores)))
        arr = {m: np.array([scores[m][b][i] for i in ids]) for m in scores}
        out["accuracy"][b] = {"items": len(ids)} | {m: round(float(arr[m].mean()), 4) for m in arr}
        for m in arr:
            for ref in ("groundex", "base"):
                if m == ref or ref not in arr:
                    continue
                diff = float(arr[m].mean() - arr[ref].mean())
                out["differences"].setdefault(f"{m} - {ref}", {})[b] = {
                    "diff": round(diff, 4),
                    "ci95": paired_bootstrap(arr[m], arr[ref], rng),
                }
    return out


def verdicts(sets: dict[str, Any], general: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for comp in COMPONENTS:
        rows = []
        for s, metrics in PRIMARY.items():
            if s not in sets:
                continue
            d = sets[s]["differences"]
            if f"{comp} - groundex" not in d or "seed7 - groundex" not in d:
                continue  # a model not run on this set (only while results come in)
            for m in metrics:
                ab = d[f"{comp} - groundex"][m]
                yard = abs(d["seed7 - groundex"][m]["diff"])
                rows.append(_verdict(s, m, ab["diff"], ab["ci95"], yard))
        if general:
            gd = general["differences"]
            for b in BENCHMARKS if f"{comp} - groundex" in gd and "seed7 - groundex" in gd else []:
                ab = gd[f"{comp} - groundex"][b]
                yard = abs(gd["seed7 - groundex"][b]["diff"])
                rows.append(_verdict("general", b, ab["diff"], ab["ci95"], yard))
        out[comp] = {"removed": COMPONENTS[comp], "checks": rows, "matters_on": [r for r in rows if r["matters"]]}
    return out


def _verdict(s: str, metric: str, diff: float, ci: list[float], yard: float) -> dict[str, Any]:
    beyond = abs(diff) > yard
    excludes = ci[0] > 0 or ci[1] < 0
    return {
        "set": s,
        "metric": metric,
        "diff_vs_released": diff,
        "ci95": ci,
        "seed7_distance": round(yard, 4),
        "beyond_seed_distance": beyond,
        "ci_excludes_0": excludes,
        "matters": beyond and excludes,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", action="append", required=True, help="name=items.jsonl (seed4, real, sroie)")
    ap.add_argument("--run", action="append", required=True, help="model:set=replies.jsonl[.gz]")
    ap.add_argument("--general", action="append", default=[], help="model=<general check folder>")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    item_sets = dict(x.split("=", 1) for x in args.set)
    runs: dict[str, dict[str, str]] = {}
    for x in args.run:
        key, path = x.split("=", 1)
        model, s = key.split(":")
        runs.setdefault(s, {})[model] = path
    sets: dict[str, Any] = {}
    for s, items_path in item_sets.items():
        rows = load_rows(items_path)
        items = {r["id"]: r for r in rows}
        ids = [r["id"] for r in rows]
        scored = {m: score_run(items, p, ids) for m, p in runs[s].items()}
        pairs = [(m, "groundex") for m in scored if m not in ("groundex", "base")]
        pairs += [(m, "base") for m in scored if m != "base"]
        sets[s] = {
            "items": len(ids),
            "models": {m: summarise(v) for m, v in scored.items()},
            "differences": compare(scored, pairs, np.random.default_rng(7)),
            "replies": {m: Path(p).name for m, p in runs[s].items()},
        }
    general = (
        general_section(dict(x.split("=", 1) for x in args.general), np.random.default_rng(7))
        if args.general
        else None
    )
    out = {
        "what": "Data ablations of the released recipe (seed 42, 2 epochs, one H100 each): no-rw drops the 841 rewrites "
        "made with Nebius Token Factory (5,907 rows), no-gen drops the 907 general rows (5,841 rows); seed7 is the full "
        "recipe at training seed 7, the yardstick for training-seed noise",
        "registration": "results/EXPERIMENTS.md, 20261209-ablations (registered 2026-12-08 23:00 IST, before training)",
        "primary": PRIMARY | {"general": BENCHMARKS},
        "sets": sets,
        "general_check": general,
        "verdicts": verdicts(sets, general),
    }
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({c: [f"{r['set']}:{r['metric']}" for r in v["matters_on"]] for c, v in out["verdicts"].items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
