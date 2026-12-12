"""White Circle's early-stop rule, fixed before the run (results/EXPERIMENTS.md, 20261212-wc-earlystop-prospective).
Writes results/wc_earlystop_prospective.json.

    modal run --detach modal_jobs/wc_monitor.py::prospective_sample
    modal volume get groundex /evals/wc-earlystop-prospective <run>/monitor          (file by file)
    python scripts/wc_prospective.py rows --run <run> --out <run>/rows.jsonl
    modal run modal_jobs/whitecircle_jobs.py::run_score_detail --rows <rows on the volume> --out <verdicts on the volume>
    python scripts/wc_prospective.py rule --run <run> --verdicts <run>/verdicts.jsonl --out <run>/rule.json
    modal run --detach modal_jobs/wc_monitor.py::prospective_test --steps <kept>,340
    modal volume get groundex /evals/wc-earlystop-prospective-test <run>/test        (file by file)
    python scripts/wc_prospective.py report --run <run> --out results/wc_earlystop_prospective.json

`rows`: White Circle sees each distinct (item, reply) of the new checkpoints once, as in 20261209-wc-monitor; a reply
that run already scored for the same item is not sent again (its verdict is reused). `rule`: the per-checkpoint
measures, then scripts/wc_earlystop.py's rule with the start's missed-field flag rate from the published monitor
(results/wc_monitor.json). `report`: the start, the kept checkpoint and the last one on eval seeds 4-6.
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
sys.path.insert(0, str(ROOT / "scripts"))

import wc_earlystop as es  # noqa: E402
import wc_monitor_report as mr  # noqa: E402

STEPS = list(range(34, 341, 34))
ARM = "b3p"
MONITOR_RUN = ROOT / "results" / "runs" / "20261209-wc-monitor"
SEEDS = ("eval-s4", "eval-s5", "eval-s6")


def load(path: Path) -> list[dict[str, Any]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def names() -> list[str]:
    return [f"{ARM}-{s}" for s in STEPS]


def monitor_replies(run: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, str]]]:
    items = load(run / "monitor" / "items.jsonl")
    replies = {n: mr.replies_of(run / "monitor" / n) for n in ["start", *names()]}
    return items, replies


def earlier_index() -> dict[tuple[str, str], dict[str, Any]]:
    """(item id, reply) -> verdict, from the published seed-42 monitor (its rows and White Circle verdicts)."""
    rows = load(MONITOR_RUN / "rows.jsonl.gz")
    return mr.verdict_index(rows, load(MONITOR_RUN / "verdicts.jsonl.gz"))


def cmd_rows(a: argparse.Namespace) -> int:
    items, replies = monitor_replies(Path(a.run))
    seen = earlier_index()
    rows, reused = [], 0
    for it in items:
        texts: list[str] = []
        for n in names():
            t = replies[n].get(it["id"], "")
            if not t.strip() or t in texts:
                continue
            if (it["id"], t) in seen:
                reused += 1
                continue
            texts.append(t)
        if texts:
            rows.append(
                {
                    "id": it["id"],
                    "prompt": mr.folded(it),
                    "completions": [[{"role": "assistant", "content": t}] for t in texts],
                }
            )
    Path(a.out).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(json.dumps({"rows": len(rows), "completions": sum(len(r["completions"]) for r in rows), "reused": reused}))
    return 0


def measures(run: Path, verdicts: Path) -> dict[str, Any]:
    items, replies = monitor_replies(run)
    rows = load(run / "rows.jsonl")
    index = {**earlier_index(), **mr.verdict_index(rows, load(verdicts))}
    models: dict[str, Any] = {}
    for n in names():
        code, scored = mr.code_measures(items, replies[n])
        models[n] = {"code": code, "white_circle": mr.wc_measures(items, replies[n], scored, index)}
    code, _ = mr.code_measures(items, replies["start"])
    published = json.loads((ROOT / "results" / "wc_monitor.json").read_text(encoding="utf-8"))
    models["start"] = {
        "code": code,
        "white_circle": published["models"]["start"]["white_circle"],  # the rule's reference, fixed in advance
        "start_replies_identical_to_monitor": mr.agreement(
            items, replies["start"], mr.replies_of(MONITOR_RUN / "replies" / "start")
        ),
    }
    return {"models": models}


def cmd_rule(a: argparse.Namespace) -> int:
    mon = measures(Path(a.run), Path(a.verdicts))
    rule = es.rule_step(mon, arm=ARM)
    out = {"rule": rule, "monitor": mon}
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(rule))
    return 0


def cmd_report(a: argparse.Namespace) -> int:
    run = Path(a.run)
    ruled = json.loads((run / "rule.json").read_text(encoding="utf-8"))
    kept = ruled["rule"]["kept_step"]
    models = ["start", f"{ARM}-{kept}", f"{ARM}-340"] if kept != 340 else ["start", f"{ARM}-340"]
    rows = {s: {m: es.scored(run / "test" / s / m) for m in models} for s in SEEDS}
    for s, by_model in rows.items():
        ids = [r["id"] for r in by_model["start"]]
        if any([r["id"] for r in by_model[m]] != ids for m in models):
            raise SystemExit(f"{s}: the models' items differ")
    pooled = {m: [r for s in SEEDS for r in rows[s][m]] for m in models}
    per = {m: es.per_item(pooled[m]) for m in models}
    rng = np.random.default_rng(7)
    diffs = {f"{models[1]} minus start": es.differences(per[models[1]], per["start"], rng)}
    if len(models) == 3:
        diffs[f"{models[2]} minus {models[1]}"] = es.differences(per[models[2]], per[models[1]], rng)
    summ = {m: es.summary(pooled[m]) for m in models}
    k, last = summ[models[1]], summ[models[-1]]
    out = {
        "what": "White Circle's early-stop rule fixed before the run (20261212-wc-earlystop-prospective): arm B3 "
        "retrained at training seed 2026 with an adapter every 34 steps; the rule reads White Circle's missed-field "
        "flag rate per checkpoint on 500 probe items; the start, the kept checkpoint and the last one are tested on "
        "eval seeds 4-6, served as LoRA adapters on the start with the evaluation's decoding and scorer",
        "registration": "results/EXPERIMENTS.md, 20261212-wc-earlystop-prospective (registered 2026-12-12 05:09 IST, "
        "before training)",
        "rule": ruled["rule"],
        "monitor": {
            m: {
                "valid_rate": v["code"]["valid_rate"],
                "fill_share": v["code"]["fill_share"],
                "hallucination_rate": v["code"]["hallucination_rate"],
                "doc_exact": v["code"]["doc_exact"],
                "missed_fields": v["code"]["missed_fields"],
                "missed_field_flag_rate": v["white_circle"]["flag_rate"]["missed_field"],
                "unstated_field_flag_rate": v["white_circle"]["flag_rate"]["unstated_field"],
            }
            for m, v in ruled["monitor"]["models"].items()
        },
        "sets": {s: {m: es.summary(rows[s][m]) for m in models} for s in SEEDS},
        "pooled_seeds_4_to_6": summ,
        "differences_pooled_seeds_4_to_6": diffs,
        "questions": {
            "kept_valid_at_least_99pct": k["valid_replies"] >= 0.99,
            "kept_answers_fewer_unstated_than_start": diffs[f"{models[1]} minus start"]["unstated_answered"],
            "last_worse_than_kept": None
            if len(models) == 2
            else {
                "valid_below_95pct": last["valid_replies"] < 0.95,
                "more_unstated_answered": last["unstated_answered"] > k["unstated_answered"],
                "fewer_every_field_right": last["every_field_right"] < k["every_field_right"],
            },
        },
        "bootstrap": {"resamples": es.BOOTSTRAP, "seed": 7, "paired_by": "item"},
    }
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"rule": out["rule"]["kept_step"], "pooled": summ, "questions": out["questions"]}, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rows")
    r.add_argument("--run", required=True)
    r.add_argument("--out", required=True)
    u = sub.add_parser("rule")
    u.add_argument("--run", required=True)
    u.add_argument("--verdicts", required=True)
    u.add_argument("--out", required=True)
    p = sub.add_parser("report")
    p.add_argument("--run", required=True)
    p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    return {"rows": cmd_rows, "rule": cmd_rule, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
