"""Inventory of the entry's Modal use: every billed Modal app run, matched to the run folder whose saved Modal log
names it, with its cost by resource. Writes results/modal_usage.json.

    modal billing report --start 2026-12-01 --show-resources --json > results/runs/20261210-modal-usage/report.json
    python scripts/modal_usage.py --report results/runs/20261210-modal-usage/report.json --out results/modal_usage.json

The billing report lists, per app run (object_id) and day, the metered cost of each resource (H100, L4, CPU, memory,
network egress). A run folder in results/runs/ is matched to an app run when one of its saved logs contains the app
run's id (Modal prints "View app at .../ap-..." when a job starts). Costs are Modal's metered costs, all covered by
credits; storage of the shared volume is billed outside apps and is not in the report.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_ID = re.compile(r"\b(ap-[A-Za-z0-9]{20,24})\b")
# what each Modal app of the entry ran (app names are set in modal_jobs/*.py)
APPS = {
    "groundex-sft": "Halo SFT training (LoRA) and merges",
    "groundex-grpo": "Halo offline GRPO training (the White Circle study arms and their pilots)",
    "groundex-eval": "Evaluations on vLLM: base, SFT versions, study arms, general check",
    "groundex-train-sh-check": "Clean retrains of the released recipe from the repository's run command",
    "groundex-repro": "Reruns of the evaluation from a fresh checkout",
    "groundex-wc-monitor": "The registered training monitor (checkpoints every 34 steps, each evaluated)",
    "groundex-local-feasibility": "The one-GPU (24 GB L4) feasibility run behind the local-use claim",
    "groundex-nuextract": "NuExtract 2.0 8B as an open extraction baseline on SROIE",
    "groundex-publish": "Uploads of the merged model to Hugging Face",
    "groundex-whitecircle": "White Circle policy scoring (Halo score-offline-grpo on CPU)",
    "groundex-demo-guard": "Cost guard of the demo Space (CPU cron every 10 minutes)",
    "groundex-ifeval-items": "IFEval scoring for the general check (CPU)",
    "groundex-probe": "Probe item generation (CPU)",
    "groundex-serve": "The showcase's Try it endpoint: groundex on one L4, scaled to zero, keyed and capped (with its CPU web front and daily totals job)",
    "groundex-serve-snapcheck": "A check of GPU memory snapshots for the Try it endpoint (20261212-serve-snapshot)",
}


def logs_by_app(runs_root: Path) -> dict[str, set[str]]:
    found: dict[str, set[str]] = collections.defaultdict(set)
    for p in sorted(runs_root.rglob("*")):
        if p.suffix not in (".log", ".txt") or not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        run = p.relative_to(runs_root).parts[0]
        for a in set(APP_ID.findall(text)):
            found[a].add(run)
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--report", required=True)
    ap.add_argument("--runs-root", default=str(ROOT / "results" / "runs"))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = json.loads(Path(args.report).read_text(encoding="utf-8"))
    by_obj: dict[str, dict] = {}
    for r in rows:
        o = by_obj.setdefault(
            r["object_id"],
            {"app": r["description"], "days": set(), "cost": 0.0, "resources": collections.defaultdict(float)},
        )
        c = float(r["cost"])
        o["cost"] += c
        o["resources"][r["resource"]] += c
        o["days"].add(r["interval_start"][:10])
    found = logs_by_app(Path(args.runs_root))

    def r2(x: float) -> float:
        return round(x, 2)

    apps: dict[str, dict] = {}
    runs: dict[str, dict] = {}
    resources: dict[str, float] = collections.defaultdict(float)
    unmatched = {"app_runs": 0, "cost_usd": 0.0}
    unmatched_by_app: dict[str, list[float]] = collections.defaultdict(lambda: [0, 0.0])
    for oid, o in by_obj.items():
        a = apps.setdefault(
            o["app"],
            {
                "what": APPS.get(o["app"], ""),
                "app_runs": 0,
                "cost_usd": 0.0,
                "resources": collections.defaultdict(float),
            },
        )
        a["app_runs"] += 1
        a["cost_usd"] += o["cost"]
        for k, v in o["resources"].items():
            a["resources"][k] += v
            resources[k] += v
        folders = sorted(found.get(oid, ()))
        if not folders:
            unmatched["app_runs"] += 1
            unmatched["cost_usd"] += o["cost"]
            unmatched_by_app[o["app"]][0] += 1
            unmatched_by_app[o["app"]][1] += o["cost"]
            continue
        # an app run named in several folders' logs (a shared log) is counted once, in the first folder
        f = runs.setdefault(
            folders[0],
            {
                "apps": set(),
                "app_runs": 0,
                "cost_usd": 0.0,
                "days": set(),
                "resources": collections.defaultdict(float),
            },
        )
        f["apps"].add(o["app"])
        f["app_runs"] += 1
        f["cost_usd"] += o["cost"]
        f["days"] |= o["days"]
        for k, v in o["resources"].items():
            f["resources"][k] += v
    total = sum(o["cost"] for o in by_obj.values())
    out = {
        "what": "Every billed Modal app run of the entry, from Modal's billing report, matched to its run folder",
        "report": str(Path(args.report).as_posix()),
        "period": {
            "from": min(min(o["days"]) for o in by_obj.values()),
            "to": max(max(o["days"]) for o in by_obj.values()),
        },
        "total_usd": r2(total),
        "app_runs": len(by_obj),
        "matched": {
            "app_runs": len(by_obj) - unmatched["app_runs"],
            "cost_usd": r2(total - unmatched["cost_usd"]),
            "run_folders": len(runs),
        },
        "unmatched": {
            "app_runs": unmatched["app_runs"],
            "cost_usd": r2(unmatched["cost_usd"]),
            "by_app": {
                k: {"app_runs": n, "cost_usd": r2(c)}
                for k, (n, c) in sorted(unmatched_by_app.items(), key=lambda kv: -kv[1][1])
            },
        },
        "by_resource_usd": {k: r2(v) for k, v in sorted(resources.items(), key=lambda x: -x[1])},
        "by_app": {
            k: {
                "what": v["what"],
                "app_runs": v["app_runs"],
                "cost_usd": r2(v["cost_usd"]),
                "resources_usd": {
                    rk: r2(rv) for rk, rv in sorted(v["resources"].items(), key=lambda x: -x[1]) if rv >= 0.005
                },
            }
            for k, v in sorted(apps.items(), key=lambda x: -x[1]["cost_usd"])
        },
        "by_run": {
            k: {
                "apps": sorted(v["apps"]),
                "app_runs": v["app_runs"],
                "cost_usd": r2(v["cost_usd"]),
                "days": sorted(v["days"]),
                "resources_usd": {
                    rk: r2(rv) for rk, rv in sorted(v["resources"].items(), key=lambda x: -x[1]) if rv >= 0.005
                },
            }
            for k, v in sorted(runs.items())
        },
        "note": "Metered costs, all paid from Modal credits ($0 billed). Volume storage is billed outside apps and is "
        "not in this report.",
    }
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("total_usd", "app_runs", "matched", "unmatched", "by_resource_usd")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
