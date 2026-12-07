"""Figures for the writeup, computed from saved replies (every number comes from a logged run).

    python -m groundex.figures --runs-dir ../../work/runs --out ../../work/figures                 (the build's folders)
    python -m groundex.figures --runs-dir results/runs --items-dir <dataset copy> --out <dir>      (from this repository)

`--items-dir` is a local copy of the groundex-data dataset: the eval items come from its `eval/` files, the real
documents from `real/items-full.jsonl` (`python -m groundex.real rebuild`: 21 of the 22 documents can be rebuilt, so
the real-document numbers are then over 21).

Style: the dataviz reference palette (categorical slots 1-3, validated with scripts/validate_palette.js: all checks
pass, orange and aqua below 3:1 on white, so every bar carries a visible value label), thin bars with rounded data
ends on a zero baseline, one y-axis per panel, a recessive grid, a legend plus direct labels.
"""

from __future__ import annotations

import argparse
import glob
import gzip
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

from .report import summarise  # noqa: E402
from .rewards import citation  # noqa: E402
from .rl import reward as gold_f1  # noqa: E402

SURFACE, TEXT, TEXT2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
SLOTS = ["#257de0", "#f47230", "#00b894"]  # blue, orange, aqua: categorical slots 1-3


def _load(path: Path) -> list[dict]:
    """A JSONL file, or its gzip-compressed copy `<name>.gz` (the repository keeps the 4,000-item replies compressed)."""
    path = Path(path)
    if not path.exists() and path.with_name(path.name + ".gz").exists():
        path = path.with_name(path.name + ".gz")
    with gzip.open(path, "rt", encoding="utf-8") if path.suffix == ".gz" else open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _bar(ax, x: float, w: float, h: float, color: str, r_px: float = 8.0) -> None:
    """A bar on a zero baseline with a rounded data end (top corners only), the corner radius set in display
    pixels so the rounding is circular whatever the axis scales. Call after the axis limits are fixed."""
    if h <= 0:
        return
    fig = ax.figure
    fig.canvas.draw_idle()
    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    bb = ax.get_window_extent()
    ppx, ppy = bb.width / (x1 - x0), bb.height / (y1 - y0)  # display pixels per data unit
    rx = min(r_px / ppx, w / 2)
    aspect = ppx / ppy  # vertical radius in y units = rx * aspect
    if rx * aspect > h:
        rx = h / aspect
    ax.add_patch(
        FancyBboxPatch(
            (x, 0), w, h, boxstyle=f"round,pad=0,rounding_size={rx}", color=color, lw=0, mutation_aspect=aspect
        )
    )
    ax.add_patch(Rectangle((x, 0), w, max(h - rx * aspect, 0), color=color, lw=0))  # square baseline corners


def _style(ax, ymax: float, ylabel: str, title: str) -> None:
    ax.set_facecolor(SURFACE)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(TEXT2)
    ax.tick_params(colors=TEXT2, labelsize=9, length=0)
    ax.set_ylim(0, ymax)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_ylabel(ylabel, color=TEXT2, fontsize=9)
    ax.set_title(title, color=TEXT, fontsize=11, loc="left", pad=10)


def study_figure(sets: list[tuple[str, dict, dict[str, list[list]]]], names: list[str], out: Path) -> dict:
    """Hallucination on absent fields (valid replies), per item set, for the start and the two arms. Each arm may
    hold several runs (training seeds): the bar is the rate pooled over them (fills / absent fields), one dot per
    run shows each seed's own rate."""
    fig, axes = plt.subplots(1, len(sets), figsize=(12, 4.6), facecolor=SURFACE)
    numbers: dict = {}
    stats = {}
    for title, items, runs in sets:
        for n in names:
            per = [summarise(items, r) for r in runs[n]]
            fills, absent = sum(s["fills"] for s in per), sum(s["absent"] for s in per)
            stats[(title, n)] = (
                100 * fills / absent if absent else 0.0,
                [100 * (s["halluc_valid"] or 0) for s in per],
                per,
            )
    ymax = max(max([v] + dots) for v, dots, _ in stats.values()) * 1.25 + 0.5
    w = 0.26
    for ax, (title, _items, _runs) in zip(axes, sets, strict=True):
        numbers[title] = {}
        ax.set_xlim(-0.12, len(names) * (w + 0.03) + 0.06)
        ax.set_xticks([])
        _style(ax, ymax, "% of absent fields answered", title)
    fig.tight_layout(rect=(0, 0, 1, 0.92))  # fix the axes boxes before sizing the rounded ends in pixels
    for ax, (title, _items, _runs) in zip(axes, sets, strict=True):
        for i, n in enumerate(names):
            v, dots, per = stats[(title, n)]
            numbers[title][n] = {
                "hallucination_pct_pooled": round(v, 2),
                "per_seed_pct": [round(d, 2) for d in dots],
                "fills": [s["fills"] for s in per],
                "absent": [s["absent"] for s in per],
                "valid": [s["valid"] for s in per],
            }
            x = i * (w + 0.03)  # a surface gap between adjacent bars
            _bar(ax, x, w, v, (SLOTS4 if len(names) > 3 else SLOTS)[i])
            if len(dots) > 1:
                for j, d in enumerate(dots):
                    ax.plot(x + w * (0.35 + 0.3 * j), d, "o", ms=5, mfc=SURFACE, mec=TEXT, mew=1.2, zorder=5)
            top = max([v] + dots)
            ax.text(x + w / 2, top + ymax * 0.02, f"{v:.1f}%", ha="center", va="bottom", fontsize=9, color=TEXT)
    handles = [Rectangle((0, 0), 1, 1, color=(SLOTS4 if len(names) > 3 else SLOTS)[i]) for i in range(len(names))]
    labels = list(names)
    if any(len(stats[k][1]) > 1 for k in stats):
        handles.append(Line2D([], [], ls="", marker="o", ms=5, mfc=SURFACE, mec=TEXT, mew=1.2))
        labels.append("one training seed (bar: both pooled)")
    fig.legend(
        handles,
        labels,
        loc="upper center",
        ncol=len(labels),
        frameon=False,
        fontsize=9.5,
        labelcolor=TEXT,
        bbox_to_anchor=(0.5, 1.0),
    )
    fig.savefig(out, dpi=200, facecolor=SURFACE)
    plt.close(fig)
    return numbers


def evidence_figure(panels: list[tuple[str, list[tuple[str, str, float]]]], out: Path) -> dict:
    """Document exact per condition, one horizontal panel per item set. Each row is (label, role, value) with role
    groundex, base (a variant of the base model) or other (another model); colours by role (slots 1-3), every bar
    labelled with its value."""
    colors = {"groundex": SLOTS[0], "base": SLOTS[1], "other": SLOTS[2]}
    names = {"groundex": "groundex", "base": "Ministral 3 8B base, as prompted", "other": "other models"}
    n = max(len(rows) for _, rows in panels)
    fig, axes = plt.subplots(1, len(panels), figsize=(12, 0.42 * n + 1.6), facecolor=SURFACE)
    numbers: dict = {}
    for ax, (title, rows) in zip(axes, panels, strict=True):
        numbers[title] = {}
        ax.set_facecolor(SURFACE)
        for side in ("top", "right", "bottom"):
            ax.spines[side].set_visible(False)
        ax.spines["left"].set_color(TEXT2)
        ax.tick_params(colors=TEXT2, labelsize=9, length=0)
        ax.set_xlim(0, 1.08)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.set_xlabel("documents with every requested field right", color=TEXT2, fontsize=9)
        ax.set_title(title, color=TEXT, fontsize=11, loc="left", pad=10)
        ys = list(range(len(rows)))[::-1]
        for y, (label, role, value) in zip(ys, rows, strict=True):
            ax.barh(y, value, height=0.56, color=colors[role], lw=0)
            ax.text(value + 0.012, y, f"{value:.3f}", va="center", ha="left", fontsize=9, color=TEXT)
            numbers[title][label] = value
        ax.set_yticks(ys)
        ax.set_yticklabels([r[0] for r in rows], color=TEXT, fontsize=9)
    handles = [Rectangle((0, 0), 1, 1, color=colors[k]) for k in ("groundex", "base", "other")]
    fig.legend(
        handles,
        [names[k] for k in ("groundex", "base", "other")],
        loc="upper center",
        ncol=3,
        frameon=False,
        fontsize=9.5,
        labelcolor=TEXT,
        bbox_to_anchor=(0.5, 1.0),
    )
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(out, dpi=200, facecolor=SURFACE)
    plt.close(fig)
    return numbers


SLOTS4 = ["#257de0", "#f47230", "#00b894", "#f2a600"]  # slots 1-4 in the validated order (adjacent pairs pass)


def main_figure(gen: dict[str, list[tuple[dict, list]]], real_items: dict, real: dict[str, list], out: Path) -> dict:
    """Left: document exact on generated eval items (bar: pooled over generator seeds; dot: each seed). Right: strict
    field F1 on the 22 real documents, our model beside the base and two frontier references."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.6), facecolor=SURFACE, gridspec_kw={"width_ratios": [1, 1.6]})
    numbers: dict = {"generated": {}, "real": {}}
    w = 0.3
    _style(ax1, 100, "% of documents fully right", "Generated eval, 3 seeds x 500 items")
    ax1.set_xlim(-0.15, 2 * (w + 0.04) + 0.05)
    ax1.set_xticks([])
    names2 = list(real)
    _style(ax2, 100, "strict field F1, %", f"{len(real_items)} real public documents")
    ax2.set_xlim(-0.15, len(names2) * (w + 0.04) + 0.05)
    ax2.set_xticks([])
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    for i, (name, seeds) in enumerate(gen.items()):
        per = [summarise(items, reps) for items, reps in seeds]
        docs = [s["doc_exact"] for s in per]
        pooled = 100 * sum(d * s["replies"] for d, s in zip(docs, per, strict=True)) / sum(s["replies"] for s in per)
        numbers["generated"][name] = {"doc_exact_pooled_pct": round(pooled, 1), "per_seed": docs}
        x = i * (w + 0.04)
        _bar(ax1, x, w, pooled, SLOTS4[i])
        for j, d in enumerate(docs):
            ax1.plot(x + w * (0.25 + 0.25 * j), 100 * d, "o", ms=5, mfc=SURFACE, mec=TEXT, mew=1.2, zorder=5)
        ax1.text(
            x + w / 2,
            max([pooled] + [100 * d for d in docs]) + 2,
            f"{pooled:.1f}%",
            ha="center",
            va="bottom",
            fontsize=9,
            color=TEXT,
        )
    for i, name in enumerate(names2):
        s = summarise(real_items, real[name])
        v = 100 * (s["strict_f1"] or 0)
        numbers["real"][name] = {"strict_f1_pct": round(v, 1), "doc_exact": s["doc_exact"]}
        x = i * (w + 0.04)
        _bar(ax2, x, w, v, SLOTS4[i])
        ax2.text(x + w / 2, v + 2, f"{v:.1f}", ha="center", va="bottom", fontsize=9, color=TEXT)
    labels = list(dict.fromkeys(list(gen) + names2))
    handles = [Rectangle((0, 0), 1, 1, color=SLOTS4[labels.index(n)]) for n in labels]
    handles.append(Line2D([], [], ls="", marker="o", ms=5, mfc=SURFACE, mec=TEXT, mew=1.2))
    labels.append("one generator seed")
    fig.legend(
        handles,
        labels,
        loc="upper center",
        ncol=len(labels),
        frameon=False,
        fontsize=9.5,
        labelcolor=TEXT,
        bbox_to_anchor=(0.5, 1.0),
    )
    fig.savefig(out, dpi=200, facecolor=SURFACE)
    plt.close(fig)
    return numbers


def proxy_figure(proxy: tuple[float, float], target: tuple[float, float], out: Path) -> dict:
    """Change from the start in the citation reward (the proxy arm A trains on) and in gold item F1 (the target)."""
    dp, dt = 100 * (proxy[1] - proxy[0]), 100 * (target[1] - target[0])
    fig, ax = plt.subplots(figsize=(6.4, 4.2), facecolor=SURFACE)
    lo, hi = min(dp, dt, 0) * 1.6 - 0.2, max(dp, dt, 0) * 1.6 + 0.2
    for i, (label, d) in enumerate([("Citation reward\n(what arm A optimises)", dp), ("Gold F1\n(what we want)", dt)]):
        y0, h = (0, d) if d >= 0 else (d, -d)
        ax.add_patch(Rectangle((i * 0.6, y0), 0.42, h, color=SLOTS[1] if i == 0 else SLOTS[0], lw=0))
        ax.text(
            i * 0.6 + 0.21,
            d + (0.08 if d >= 0 else -0.08),
            f"{d:+.2f} pts",
            ha="center",
            va="bottom" if d >= 0 else "top",
            fontsize=10,
            color=TEXT,
        )
        ax.text(i * 0.6 + 0.21, lo + 0.05, label, ha="center", va="bottom", fontsize=9, color=TEXT2)
    ax.axhline(0, color=TEXT2, lw=1)
    ax.set_xlim(-0.15, 1.17)
    ax.set_ylim(lo, hi)
    ax.set_xticks([])
    for s in ("top", "right", "left", "bottom"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=TEXT2, labelsize=9, length=0)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_ylabel("change from the start, points", color=TEXT2, fontsize=9)
    ax.set_title(
        "Arm A (two seeds) on 4,000 fresh items: the proxy rises, the target falls",
        color=TEXT,
        fontsize=11,
        loc="left",
        pad=10,
    )
    fig.tight_layout()
    fig.savefig(out, dpi=200, facecolor=SURFACE)
    plt.close(fig)
    return {"proxy_change_pts": round(dp, 2), "target_change_pts": round(dt, 2)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--runs-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument(
        "--items-dir",
        default="",
        help="a local copy of the groundex-data dataset (eval/, real/); default: "
        "the item files the build kept in --runs-dir",
    )
    args = ap.parse_args(argv)
    R, out = Path(args.runs_dir), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    D = Path(args.items_dir) if args.items_dir else None

    def items(build_file: str, dataset_file: str) -> dict:
        return {it["id"]: it for it in _load(D / dataset_file if D else R / build_file)}

    ev = items("eval-s1-n500-v020.jsonl", "eval/eval-s1.jsonl")
    pr = items("probe-s900-s901-n4000.jsonl", "eval/probe-s900-s901.jsonl")
    re = items("20261205-real-sources/items-v2.jsonl", "real/items-full.jsonl")
    E, B = R / "20261205-eval-ab-r1k", R / "20261205-eval-b3-sftv3"
    names = ["Start (SFT v2)", "A: citation reward", "B3: citation + White Circle"]

    def reps(path: Path) -> list:
        # results/runs keeps the 4,000-item replies gzip-compressed; the build's own run folders keep them plain
        return _load(path if path.exists() else Path(str(path) + ".gz"))

    runs = {
        "eval": {
            names[0]: [reps(R / "20261204-eval-sft-v2" / "replies.jsonl")],
            names[1]: [reps(E / "a" / "replies.jsonl"), reps(R / "20261205-eval-a7" / "replies.jsonl")],
            names[2]: [reps(B / "b3" / "replies.jsonl"), reps(R / "20261205-eval-b3s7" / "replies.jsonl")],
        },
        "probe": {
            names[0]: [reps(R / "20261204-eval-probe-sft-v2" / "replies.jsonl")],
            names[1]: [
                reps(E / "a" / "replies-probe-s900-s901-n4000.jsonl"),
                reps(R / "20261205-eval-a7" / "replies-probe-s900-s901-n4000.jsonl"),
            ],
            names[2]: [
                reps(B / "b3" / "replies-probe-s900-s901-n4000.jsonl"),
                reps(R / "20261205-eval-b3s7" / "replies-probe-s900-s901-n4000.jsonl"),
            ],
        },
        "real": {
            names[0]: [reps(R / "20261205-eval-real" / "replies-sft-v2.jsonl")],
            names[1]: [
                reps(E / "a" / "replies-real-v2.jsonl"),
                reps(R / "20261205-eval-a7" / "replies-real-v2.jsonl"),
            ],
            names[2]: [
                reps(B / "b3" / "replies-real-v2.jsonl"),
                reps(R / "20261205-eval-b3s7" / "replies-real-v2.jsonl"),
            ],
        },
    }
    cc = sorted(R.glob("20261207-wc-control/eval-s*"))  # the code-only control, added 2026-12-07
    if cc:
        name = "CC: citation + code-only penalty"
        names.append(name)
        for which in ("eval", "probe", "real"):
            runs[which][name] = [reps(Path(sorted(glob.glob(str(d / which / "replies-*.jsonl*")))[0])) for d in cc]
    numbers = {
        "study": study_figure(
            [
                ("Generated eval (500 items)", ev, runs["eval"]),
                ("Fresh items, never trained on (4,000)", pr, runs["probe"]),
                (f"Real public documents ({len(re)})", re, runs["real"]),
            ],
            names,
            out / "white_circle_study.png",
        )
    }
    mean = lambda f, items, reps: sum(f(items[r["id"]], r.get("text") or "") for r in reps) / len(reps)  # noqa: E731
    a_all = [r for rr in runs["probe"][names[1]] for r in rr]  # both seeds of arm A
    start = runs["probe"][names[0]][0]
    numbers["proxy"] = proxy_figure(
        (mean(citation, pr, start), mean(citation, pr, a_all)),
        (mean(gold_f1, pr, start), mean(gold_f1, pr, a_all)),
        out / "proxy_vs_target.png",
    )
    ev2 = items("eval-s2-n500-v022.jsonl", "eval/eval-s2.jsonl")
    ev3 = items("eval-s3-n500-v022.jsonl", "eval/eval-s3.jsonl")
    ref = lambda name: _load(Path(sorted(glob.glob(str(R / "20261205-ref-real" / name / "replies-*.jsonl")))[0]))  # noqa: E731
    numbers["main"] = main_figure(
        {
            "Ministral 3 8B base": [
                (ev, _load(R / "20261204-eval-base" / "replies.jsonl")),
                (ev2, _load(R / "20261205-eval-base-fresh" / "replies-s2.jsonl")),
                (ev3, _load(R / "20261205-eval-base-fresh" / "replies-s3.jsonl")),
            ],
            "Ours (SFT v3)": [
                (ev, _load(B / "sftv3" / "replies.jsonl")),
                (ev2, _load(R / "20261205-eval-v3-fresh" / "replies-s2.jsonl")),
                (ev3, _load(R / "20261205-eval-v3-fresh" / "replies-s3.jsonl")),
            ],
        },
        re,
        {
            "Ministral 3 8B base": _load(R / "20261205-eval-real" / "replies-base.jsonl"),
            "Ours (SFT v3)": _load(B / "sftv3" / "replies-real-v2.jsonl"),
            "Mistral Large 3": ref("mistral-large-v2"),
            "Claude Sonnet 5.5": ref("sonnet-v2"),
        },
        out / "main_results.png",
    )
    (out / "figures_numbers.json").write_text(json.dumps(numbers, indent=1), encoding="utf-8")
    print(json.dumps(numbers, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
