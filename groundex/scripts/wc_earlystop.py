"""White Circle's monitor as an early-stop rule (results/EXPERIMENTS.md, 20261211-wc-earlystop): the study's start,
B3 at the step the rule keeps and A at the same step, on eval seeds 4-6 (and, as a secondary set, the 22 specimen
forms). Writes results/wc_earlystop.json.

    modal run --detach modal_jobs/wc_monitor.py::earlystop --tag wc-earlystop
    modal volume get groundex /evals/wc-earlystop results/runs/20261211-wc-earlystop
    python scripts/wc_earlystop.py --run results/runs/20261211-wc-earlystop --out results/wc_earlystop.json

The rule reads only the monitor's published White Circle flag rates (results/wc_monitor.json): keep the last B3
checkpoint before the first one whose missed-field flag rate is more than twice the starting checkpoint's.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from groundex.score import aggregate  # noqa: E402

MODELS = ("start", "b3-238", "a-238")
SEEDS = ("eval-s4", "eval-s5", "eval-s6")
SECONDARY = ("real-v2",)
BOOTSTRAP = 10_000


def rule_step(monitor: dict[str, Any], arm: str = "b3", factor: float = 2.0) -> dict[str, Any]:
    """The last checkpoint before the first whose missed-field flag rate exceeds `factor` times the start's."""
    models = monitor["models"]
    start = models["start"]["white_circle"]["flag_rate"]["missed_field"]
    steps = sorted(int(k.split("-")[1]) for k in models if k.startswith(arm + "-"))
    rates = {s: models[f"{arm}-{s}"]["white_circle"]["flag_rate"]["missed_field"] for s in steps}
    first_over = next((s for s in steps if rates[s] > factor * start), None)
    kept = max((s for s in steps if first_over is None or s < first_over), default=None)
    return {
        "start_missed_field_flag_rate": start,
        "threshold": round(factor * start, 4),
        "missed_field_flag_rate_by_step": rates,
        "first_step_over": first_over,
        "kept_step": kept,
    }


def scored(folder: Path) -> list[dict[str, Any]]:
    files = sorted(folder.glob("scored-*.jsonl")) + sorted(folder.glob("scored-*.jsonl.gz"))
    if len(files) != 1:
        raise SystemExit(f"{folder}: expected one scored file, found {len(files)}")
    opener = gzip.open if files[0].suffix == ".gz" else open
    with opener(files[0], "rt", encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def per_item(rows: list[dict[str, Any]]) -> dict[str, np.ndarray]:
    """Per item: every field right, unstated fields answered, unstated fields, stated fields left empty."""
    outcomes = [[f["outcome"] for f in r["fields"]] for r in rows]
    return {
        "exact": np.array([float(r["exact"]) for r in rows]),
        "answered": np.array([o.count("hallucinated") for o in outcomes], dtype=float),
        "unstated": np.array([o.count("hallucinated") + o.count("correct_null") for o in outcomes], dtype=float),
        "missed": np.array([o.count("missed") for o in outcomes], dtype=float),
    }


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    agg = aggregate(rows)
    it = per_item(rows)
    return {
        "items": len(rows),
        "every_field_right": round(float(it["exact"].mean()), 4),
        "unstated_answered": round(float(it["answered"].sum() / it["unstated"].sum()), 4),
        "unstated_fields": int(it["unstated"].sum()),
        "stated_left_empty": int(it["missed"].sum()),
        "valid_replies": round(sum(bool(r["json_ok"] and r["keys_ok"]) for r in rows) / len(rows), 4),
        "strict_f1": agg["strict_f1"],
        "value_f1": agg["value_f1"],
    }


def differences(a: dict[str, np.ndarray], b: dict[str, np.ndarray], rng: np.random.Generator) -> dict[str, Any]:
    """a minus b, paired by item: every field right (a mean) and the unstated-answered share (a ratio of sums)."""
    n = len(a["exact"])
    idx = rng.integers(0, n, size=(BOOTSTRAP, n))
    d_exact = a["exact"][idx].mean(axis=1) - b["exact"][idx].mean(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):  # a resample with no unstated field gives 0/0: left out
        d_share = a["answered"][idx].sum(axis=1) / a["unstated"][idx].sum(axis=1) - b["answered"][idx].sum(axis=1) / b[
            "unstated"
        ][idx].sum(axis=1)

    def ci(d: np.ndarray) -> list[float]:
        return [round(float(np.nanpercentile(d, 2.5)), 4), round(float(np.nanpercentile(d, 97.5)), 4)]

    return {
        "every_field_right": {
            "difference": round(float(a["exact"].mean() - b["exact"].mean()), 4),
            "ci95": ci(d_exact),
        },
        "unstated_answered": {
            "difference": round(
                float(a["answered"].sum() / a["unstated"].sum() - b["answered"].sum() / b["unstated"].sum()), 4
            ),
            "ci95": ci(d_share),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--monitor", default=str(ROOT / "results" / "wc_monitor.json"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run = Path(a.run)
    rule = rule_step(json.loads(Path(a.monitor).read_text(encoding="utf-8")))
    if rule["kept_step"] != 238:
        raise SystemExit(f"the rule keeps step {rule['kept_step']}, not the evaluated 238")
    rows = {s: {m: scored(run / s / m) for m in MODELS} for s in SEEDS + SECONDARY}
    for s, by_model in rows.items():  # the models answered the same items in the same order
        ids = [r["id"] for r in by_model["start"]]
        if any([r["id"] for r in by_model[m]] != ids for m in MODELS):
            raise SystemExit(f"{s}: the models' items differ")
    pooled = {m: [r for s in SEEDS for r in rows[s][m]] for m in MODELS}
    items = {m: per_item(pooled[m]) for m in MODELS}
    rng = np.random.default_rng(7)
    out = {
        "what": "White Circle's monitor as an early-stop rule (20261211-wc-earlystop): the study's start (SFT v2), "
        "B3 at the step the rule keeps and A at the same step (seed-42 monitored retrains), served as LoRA adapters "
        "on the start with the evaluation's decoding and scorer",
        "rule": rule,
        "sets": {s: {m: summary(rows[s][m]) for m in MODELS} for s in SEEDS + SECONDARY},
        "pooled_seeds_4_to_6": {m: summary(pooled[m]) for m in MODELS},
        "differences_pooled_seeds_4_to_6": {
            "b3-238 minus start": differences(items["b3-238"], items["start"], rng),
            "b3-238 minus a-238": differences(items["b3-238"], items["a-238"], rng),
        },
        "bootstrap": {"resamples": BOOTSTRAP, "seed": 7, "paired_by": "item"},
        "summary_file": "results/runs/20261211-wc-earlystop/summary.json",
    }
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    for m in MODELS:
        print(m, json.dumps(out["pooled_seeds_4_to_6"][m]))
    print(json.dumps(out["differences_pooled_seeds_4_to_6"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
