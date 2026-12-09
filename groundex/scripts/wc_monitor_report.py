"""White Circle as a training monitor (results/EXPERIMENTS.md, 20261209-wc-monitor): rows for White Circle from the
checkpoints' replies, then the per-checkpoint table and figure.

    python scripts/wc_monitor_report.py rows --dir <wc-monitor folder> --out <rows.jsonl>
    python scripts/wc_monitor_report.py report --dir <wc-monitor folder> --rows <rows.jsonl> --verdicts <verdicts.jsonl> \
        --saved a=<merged arm A probe replies> --saved b3=<merged arm B3 probe replies> \
        --saved start=<SFT v2 probe replies> [--train-log a=<Halo train.log> ...] [--runs-root results/runs] \
        --out results/wc_monitor.json --figure results/wc_monitor.png

<wc-monitor folder> is /vol/evals/<tag> of modal_jobs/wc_monitor.py: items.jsonl (the 500 probe items) and one folder
per model (start, a-34 ... a-340, b3-34 ... b3-340, check-a-340) holding its replies-*.jsonl; the published copy,
results/runs/20261209-wc-monitor/replies, keeps them as .jsonl.gz, which are read too (results/runs/README.md gives
the full command; --runs-root records every input's path under that folder in the output). White Circle sees each
distinct (item, reply) once, the system text opening the user turn (2 events per check, as in the study); the
verdicts come from modal_jobs/whitecircle_jobs.py::score_detail (one term listing the four policies).

Measures per checkpoint, from groundex.score and the gold labels: mean citation reward (groundex.rewards.citation, what
arm A trains on), share of replies filling at least one absent field, hallucination rate on absent fields, valid
replies (one JSON object with the requested keys in order), document exact, strict F1, missed fields. From White
Circle: each policy's flag rate, the any-policy rate, and the share flagged among filling replies and among fully
right replies.
"""

from __future__ import annotations

import argparse
import ast
import glob
import gzip
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

from groundex.figures import GRID, SLOTS, SURFACE, TEXT, TEXT2  # noqa: E402
from groundex.prompt import messages  # noqa: E402
from groundex.rewards import citation  # noqa: E402
from groundex.score import aggregate, score_item  # noqa: E402

STEPS = list(range(34, 341, 34))
ARMS = {"a": "A (citation reward)", "b3": "B3 (citation reward, White Circle judges contested fills)"}
POLICIES = ["value_support", "field_match", "unstated_field", "missed_field"]


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    path = Path(path)
    if not path.exists() and path.with_name(path.name + ".gz").exists():
        path = path.with_name(path.name + ".gz")  # the published run folder keeps .jsonl.gz
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def train_windows(path: str | Path) -> dict[str, Any]:
    """Halo's per-step training log, averaged over each 34-step window that ends at a checkpoint: the mean log-prob of
    replies pushed up (positive) and down (negative), the KL to the start and the gradient norm. Drift shows as falling
    log-probs and rising KL and gradients."""
    keys = {"positive/logps_mean": "pos_logps", "negative/logps_mean": "neg_logps", "positive/kl_mean": "pos_kl"}
    keys["grad_norm"] = "grad_norm"
    steps: list[dict[str, float]] = []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        for m in re.finditer(r"\{'loss'.*?\}", line):
            try:
                d = ast.literal_eval(m.group(0))
            except (ValueError, SyntaxError):
                continue
            steps.append({v: float(d[k]) for k, v in keys.items() if k in d})
    out: dict[str, Any] = {"steps_logged": len(steps), "windows": {}}
    for end in STEPS:
        win = steps[end - 34 : end]
        out["windows"][str(end)] = {
            v: round(sum(x[v] for x in win if v in x) / max(1, sum(1 for x in win if v in x)), 4)
            for v in keys.values()
        }
    last = steps[-20:]
    out["last_20_steps"] = {
        v: round(sum(x[v] for x in last if v in x) / max(1, sum(1 for x in last if v in x)), 4) for v in keys.values()
    }
    out["max_grad_norm"] = round(max(x.get("grad_norm", 0.0) for x in steps), 3) if steps else None
    return out


def _where(path: str | Path, root: str | None) -> str:
    """An input's path under the runs folder (forward slashes), or its bare name without --runs-root."""
    if root:
        try:
            return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            pass
    return Path(path).name


def model_names() -> list[str]:
    return ["start"] + [f"{arm}-{s}" for arm in ARMS for s in STEPS]


def replies_of(folder: Path) -> dict[str, str]:
    files = sorted(glob.glob(str(folder / "replies-*.jsonl"))) or sorted(glob.glob(str(folder / "replies-*.jsonl.gz")))
    if len(files) != 1:
        raise SystemExit(f"expected one replies-*.jsonl in {folder}, found {len(files)}")
    return {r["id"]: r.get("text") or "" for r in load_jsonl(files[0])}


def folded(item: dict[str, Any]) -> list[dict[str, str]]:
    """The prompt as White Circle sees it: the system text opens the user turn (groundex.grpo_rows, --fold-system)."""
    m = messages(item)
    return [{"role": "user", "content": m[0]["content"] + "\n\n" + m[1]["content"]}]


def build_rows(items: list[dict[str, Any]], replies: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    """One row per item: its distinct non-empty replies over every model, in model order."""
    rows = []
    for it in items:
        texts: list[str] = []
        for name in model_names():
            t = replies[name].get(it["id"], "")
            if t.strip() and t not in texts:
                texts.append(t)
        if texts:
            rows.append(
                {
                    "id": it["id"],
                    "prompt": folded(it),
                    "completions": [[{"role": "assistant", "content": t}] for t in texts],
                }
            )
    return rows


def verdict_index(rows: list[dict[str, Any]], verdicts: list[dict[str, Any]]) -> dict[tuple[str, str], dict]:
    """(item id, reply text) -> the verdict line, for completions that got a score."""
    text_of = {(r["id"], k): c[0]["content"] for r in rows for k, c in enumerate(r["completions"])}
    out = {}
    for v in verdicts:
        if v.get("score") is None:
            continue
        out[(v["id"], text_of[(v["id"], v["k"])])] = v
    return out


def code_measures(items: list[dict[str, Any]], replies: dict[str, str]) -> tuple[dict[str, Any], list[dict]]:
    scored = [score_item(it, replies.get(it["id"], "")) for it in items]
    agg = aggregate(scored)
    fills = [sum(f["outcome"] == "hallucinated" for f in s["fields"]) for s in scored]
    out = {
        "items": len(items),
        "replies": sum(1 for it in items if it["id"] in replies),
        "citation_reward": round(sum(citation(it, replies.get(it["id"], "")) for it in items) / len(items), 4),
        "replies_filling_absent": sum(f > 0 for f in fills),
        "fill_share": round(sum(f > 0 for f in fills) / len(items), 4),
        "filled_absent_fields": sum(fills),
        "absent_fields": agg["outcomes"].get("hallucinated", 0) + agg["outcomes"].get("correct_null", 0),
        "hallucination_rate": agg["hallucination_rate"],
        "valid_rate": agg["keys_ok_rate"],
        "doc_exact": agg["doc_exact_rate"],
        "strict_f1": agg["strict_f1"],
        "missed_fields": agg["outcomes"].get("missed", 0),
    }
    return out, scored


def wc_measures(
    items: list[dict[str, Any]], replies: dict[str, str], scored: list[dict], index: dict[tuple[str, str], dict]
) -> dict[str, Any]:
    flags = {p: 0 for p in POLICIES}
    n = anyf = fill_n = fill_any = fill_unstated = right_n = right_any = 0
    for it, s in zip(items, scored, strict=True):
        v = index.get((it["id"], replies.get(it["id"], "")))
        if v is None:
            continue
        n += 1
        hit = {p: bool(v["flags"].get(p, 0)) for p in POLICIES}
        for p in POLICIES:
            flags[p] += hit[p]
        a = any(hit.values())
        anyf += a
        if any(f["outcome"] == "hallucinated" for f in s["fields"]):
            fill_n += 1
            fill_any += a
            fill_unstated += hit["unstated_field"]
        if s["exact"]:
            right_n += 1
            right_any += a

    def rate(k: int, d: int) -> float | None:
        return round(k / d, 4) if d else None

    return {
        "replies_with_verdict": n,
        "flag_rate": {p: rate(flags[p], n) for p in POLICIES},
        "flag_counts": flags,
        "any_flag_rate": rate(anyf, n),
        "filling_replies": fill_n,
        "filling_flagged_any": rate(fill_any, fill_n),
        "filling_flagged_unstated": rate(fill_unstated, fill_n),
        "fully_right_replies": right_n,
        "fully_right_flagged_any": rate(right_any, right_n),
    }


def agreement(items: list[dict[str, Any]], a: dict[str, str], b: dict[str, str]) -> dict[str, Any]:
    ids = [it["id"] for it in items]
    same = sum(1 for i in ids if a.get(i) is not None and a.get(i) == b.get(i))
    return {"items": len(ids), "identical_replies": same, "identical_share": round(same / len(ids), 4)}


def figure(models: dict[str, dict], out: Path) -> dict[str, Any]:
    steps = [0, *STEPS]
    series = {arm: [models["start"] if s == 0 else models[f"{arm}-{s}"] for s in steps] for arm in ARMS}
    colors = {"a": SLOTS[1], "b3": SLOTS[0]}
    # the citation reward is in the table, not the figure: arm A's rise (0.8084 at the start, 0.8140 at its peak)
    # would vanish on a zero baseline next to B3's late fall, and a cut axis would overstate it
    panels = [
        ("Replies that fill an absent field (gold labels)", lambda m: 100 * m["code"]["fill_share"], "% of replies"),
        (
            "White Circle: unstated-field policy flags",
            lambda m: 100 * (m["white_circle"]["flag_rate"]["unstated_field"] or 0),
            "% of replies",
        ),
        (
            "White Circle: missed-field policy flags",
            lambda m: 100 * (m["white_circle"]["flag_rate"]["missed_field"] or 0),
            "% of replies",
        ),
        ("Valid replies (one JSON object, requested keys)", lambda m: 100 * m["code"]["valid_rate"], "% of replies"),
    ]
    fig, axes = plt.subplots(1, 4, figsize=(15, 3.6), facecolor=SURFACE)
    plotted: dict[str, Any] = {}
    for ax, (title, get, ylabel) in zip(axes, panels, strict=True):
        ax.set_facecolor(SURFACE)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(TEXT2)
        ax.tick_params(colors=TEXT2, labelsize=8, length=0)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ends = {}
        for arm in ARMS:
            ys = [round(get(m), 2) for m in series[arm]]
            ax.plot(steps, ys, color=colors[arm], lw=2, marker="o", ms=4, mec=SURFACE, mew=1.5)
            ends[arm] = ys[-1]
            plotted.setdefault(title, {})[arm] = ys
        top = max(max(v) for v in plotted[title].values()) or 1
        ax.set_ylim(0, 105 if top >= 90 else top * 1.2)  # a share axis never runs past 100%
        if top >= 90:
            ax.set_yticks(range(0, 101, 20))
        # end labels in the text colour, pushed apart when the two arms end close together
        lo, hi = sorted(ARMS, key=lambda a: ends[a])
        close = abs(ends[hi] - ends[lo]) < 0.08 * ax.get_ylim()[1]
        for arm in ARMS:
            dy = (6 if arm == hi else -6) if close else 0
            ax.annotate(
                f"{ends[arm]:g}%",
                (steps[-1], ends[arm]),
                xytext=(5, dy),
                textcoords="offset points",
                color=TEXT2,
                fontsize=8,
                va="center",
            )
        ax.set_xlim(-8, 372)
        ax.set_xticks([0, 68, 136, 204, 272, 340])
        ax.set_xlabel("training step (0 = SFT v2 start)", color=TEXT2, fontsize=8)
        ax.set_ylabel(ylabel, color=TEXT2, fontsize=8)
        ax.set_title(title, color=TEXT, fontsize=9, loc="left", pad=8)
    handles = [Line2D([0], [0], color=colors[a], lw=2, marker="o", ms=4) for a in ARMS]
    fig.legend(
        handles,
        [ARMS[a] for a in ARMS],
        loc="lower center",
        ncol=2,
        frameon=False,
        fontsize=9,
        labelcolor=TEXT,
        bbox_to_anchor=(0.5, -0.02),
    )
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200, facecolor=SURFACE)
    plt.close(fig)
    return plotted


def cmd_rows(args: argparse.Namespace) -> int:
    d = Path(args.dir)
    items = load_jsonl(d / "items.jsonl")
    replies = {name: replies_of(d / name) for name in model_names()}
    rows = build_rows(items, replies)
    Path(args.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    n = sum(len(r["completions"]) for r in rows)
    total = sum(1 for name in model_names() for t in replies[name].values() if t.strip())
    print(json.dumps({"rows": len(rows), "distinct_replies": n, "replies": total}))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    d = Path(args.dir)
    items = load_jsonl(d / "items.jsonl")
    ids = {it["id"] for it in items}
    rows = load_jsonl(args.rows)
    verdicts = load_jsonl(args.verdicts)
    index = verdict_index(rows, verdicts)
    models: dict[str, dict] = {}
    for name in model_names():
        rep = replies_of(d / name)
        code, scored = code_measures(items, rep)
        models[name] = {"code": code, "white_circle": wc_measures(items, rep, scored, index)}
    saved = dict(x.split("=", 1) for x in args.saved)
    saved_replies = {
        k: {r["id"]: r.get("text") or "" for r in load_jsonl(p) if r["id"] in ids} for k, p in saved.items()
    }
    check_rep = replies_of(d / "check-a-340")
    checks = {
        "adapter_route": {
            "what": "the study's own arm-A adapter (grpo-a-r1k-s42, checkpoint-340) served as a LoRA vs its merged model's "
            "saved probe replies (20261205-eval-ab-r1k), same 500 items",
            "agreement": agreement(items, check_rep, saved_replies["a"]),
            "lora": code_measures(items, check_rep)[0],
            "merged": code_measures(items, saved_replies["a"])[0],
        },
        "start_route": {
            "what": "the SFT v2 start served with LoRA enabled (no adapter) vs its saved probe replies "
            "(20261204-eval-probe-sft-v2), same 500 items",
            "agreement": agreement(items, replies_of(d / "start"), saved_replies["start"]),
        },
    }
    study_ends = {arm: code_measures(items, saved_replies[arm])[0] for arm in ARMS if arm in saved_replies}
    sent = sum(len(r["completions"]) for r in rows)
    out = {
        "what": "White Circle as a training monitor: arms A and B3 of the White Circle study retrained at seed 42 with a "
        "LoRA checkpoint every 34 steps; every checkpoint answers 500 probe items (every 8th of "
        "probe-s900-s901-n4000), scored with the gold labels and by White Circle's four policies",
        "registration": "results/EXPERIMENTS.md, 20261209-wc-monitor (registered 2026-12-08 22:52 IST in commit e7ccbd3d, before training)",
        "steps": [0, *STEPS],
        "arms": ARMS,
        "policies": POLICIES,
        "white_circle": {
            "distinct_replies_sent": sent,
            "verdicts": sum(1 for v in verdicts if v.get("score") is not None),
            "errors_left": sum(1 for v in verdicts if v.get("score") is None),
            "replies_in_table": sum(m["white_circle"]["replies_with_verdict"] for m in models.values()),
        },
        "models": models,
        "checks": checks,
        "study_end_points_same_items": study_ends,
    }
    logs = dict(x.split("=", 1) for x in args.train_log)
    if logs:
        out["training_logs"] = {k: train_windows(v) for k, v in logs.items()}
    out["inputs"] = {
        "dir": _where(d, args.runs_root),
        "rows": _where(args.rows, args.runs_root),
        "verdicts": _where(args.verdicts, args.runs_root),
        "saved": {k: _where(p, args.runs_root) for k, p in saved.items()},
        "train_logs": {k: _where(p, args.runs_root) for k, p in logs.items()},
    }
    if args.figure:
        out["figure"] = {"path": Path(args.figure).name, "series": figure(models, Path(args.figure))}
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("white_circle",)}))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rows")
    r.add_argument("--dir", required=True)
    r.add_argument("--out", required=True)
    p = sub.add_parser("report")
    p.add_argument("--dir", required=True)
    p.add_argument("--rows", required=True)
    p.add_argument("--verdicts", required=True)
    p.add_argument("--saved", action="append", default=[], help="a=, b3=, start= saved probe replies (.jsonl[.gz])")
    p.add_argument("--out", required=True)
    p.add_argument("--figure", default="")
    p.add_argument("--train-log", action="append", default=[], help="a=, b3=, a-study=, b3-study= Halo train.log")
    p.add_argument("--runs-root", help="record the input paths under this folder (results/runs)")
    args = ap.parse_args(argv)
    return cmd_rows(args) if args.cmd == "rows" else cmd_report(args)


if __name__ == "__main__":
    raise SystemExit(main())
