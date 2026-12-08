"""Secondary analyses of saved replies: post-hoc, first computed on 2026-12-07 after an independent review.

The headline metrics and the scorer (`groundex.score`) are unchanged. Nothing here was pre-registered; these numbers
answer questions the review raised about the published results:

- value F1 and value-only document exact: a field counts when its value is right, whatever its evidence;
- markup-tolerant strict F1 and document exact: evidence is compared after removing markdown table pipes, `*` and `_`
  emphasis characters, short HTML tags (`<u>`, `</sup>`, ...) and all whitespace, in both the quote and the document,
  and must still cover a labelled place; values are judged exactly as in `groundex.score`;
- paired document-level bootstrap 95% percentile intervals (10,000 resamples, numpy seed 7) for every difference, and
  exact McNemar tests on documents only one of two models gets fully right;
- the generated eval split into the eight training families and the two eval-only families;
- field vocabulary overlap: the share of requested fields whose prompt line (name, type and description, exactly as
  `groundex.prompt.field_line` writes it) also appears in a training prompt (`--train`, the SFT rows).

    python -m groundex.secondary --real-items <items.jsonl> --train <dataset>/sft/train.jsonl \
        --real base=<replies> sft-v3=<replies> mistral-large-3=<replies> claude-sonnet-5.5=<replies> \
        --eval-items-dir <dataset>/eval --eval base:1=<replies> sft-v3:1=<replies> ... --out results/secondary.json

Replies are JSONL rows {"id", "text"}, as `groundex.run_eval` saves them (`.jsonl.gz` is read too).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np

from groundex.prompt import field_line
from groundex.score import MAX_EVIDENCE_CHARS, parse_reply, read_prediction, score_item, squash_map

EVAL_ONLY_FAMILIES = {"insurance_claim", "utility_bill"}
RULES = ("strict", "tolerant", "value")
KEYS = [f"{k}_{m}" for k in RULES for m in ("f1", "doc_exact")] + ["hallucination"]
BOOTSTRAP = 10_000
CHUNK = 100
SEED = 7
_TAG = re.compile(r"<[^<>]{1,10}>")


def strip_map(text: str) -> tuple[str, list[int]]:
    """`text` without short HTML tags, `|`, `*`, `_` and whitespace, plus the original index of each kept character."""
    keep = [True] * len(text)
    for m in _TAG.finditer(text):
        for i in range(m.start(), m.end()):
            keep[i] = False
    idx = [i for i, ch in enumerate(text) if keep[i] and not ch.isspace() and ch not in "|*_"]
    return "".join(text[i] for i in idx), idx


def tolerant_evidence_ok(evidence: Any, anchors: list[list[int]], stripped: tuple[str, list[int]]) -> bool:
    """Like `groundex.score.evidence_ok`, after removing markup from both the quote and the document."""
    if not isinstance(evidence, str):
        return False
    if not squash_map(evidence)[0] or len(squash_map(evidence)[0]) > MAX_EVIDENCE_CHARS:
        return False
    ev = strip_map(evidence)[0]
    if not ev:
        return False
    sq, idx = stripped
    pos = sq.find(ev)
    while pos != -1:
        o_start, o_end = idx[pos], idx[pos + len(ev) - 1] + 1
        if any(o_start <= s and e <= o_end for s, e in anchors):
            return True
        pos = sq.find(ev, pos + 1)
    return False


def score_doc(item: dict[str, Any], reply: str) -> list[int]:
    """One document as a row: tp, fp, fn and exact for each rule (strict, tolerant, value), then fills and absent."""
    s = score_item(item, reply)
    obj = parse_reply(reply)
    stripped = strip_map(item["document"])
    c = {k: [0, 0, 0] for k in RULES}
    ok = dict.fromkeys(RULES, True)
    fills = absent = 0
    for f in s["fields"]:
        g = item["gold"][f["name"]]
        o = f["outcome"]
        if g is None:
            absent += 1
            if o == "hallucinated":
                fills += 1
                for k in RULES:
                    c[k][1] += 1
                    ok[k] = False
            continue
        _, evidence = read_prediction(obj, f["name"])
        tol = f["value_ok"] and tolerant_evidence_ok(evidence, g["anchors"] + g.get("alt_anchors", []), stripped)
        for k, right in (("strict", f["strict_ok"]), ("tolerant", tol), ("value", f["value_ok"])):
            if right:
                c[k][0] += 1
            elif o == "missed":
                c[k][2] += 1
                ok[k] = False
            else:
                # a wrong value, or (strict, tolerant) a right value without acceptable evidence: as in score.aggregate
                c[k][1] += 1
                c[k][2] += 1
                ok[k] = False
    row: list[int] = []
    for k in RULES:
        row += c[k] + [int(ok[k])]
    return row + [fills, absent]


def metrics(sums: np.ndarray, n: int) -> dict[str, np.ndarray]:
    """Rates from column sums (the last axis holds the score_doc columns)."""
    out = {}
    for j, k in enumerate(RULES):
        tp, fp, fn, exact = (sums[..., 4 * j + i] for i in range(4))
        den = 2 * tp + fp + fn
        out[f"{k}_f1"] = np.where(den > 0, 2 * tp / np.maximum(den, 1), 1.0)
        out[f"{k}_doc_exact"] = exact / n
    fills, absent = sums[..., 12], sums[..., 13]
    out["hallucination"] = np.where(absent > 0, fills / np.maximum(absent, 1), 0.0)
    return out


def summarise(m: np.ndarray) -> dict[str, Any]:
    rates = metrics(m.sum(axis=0), len(m))
    return {k: round(float(rates[k]), 4) for k in KEYS} | {"documents": len(m)}


def bootstrap(a: np.ndarray, b: np.ndarray, rng: np.random.Generator) -> dict[str, list[float]]:
    """Paired 95% percentile intervals of every rate difference a - b, resampling documents."""
    n = len(a)
    diffs: dict[str, list[np.ndarray]] = {k: [] for k in KEYS}
    for _ in range(BOOTSTRAP // CHUNK):
        pick = rng.integers(0, n, size=(CHUNK, n))
        ra, rb = metrics(a[pick].sum(axis=1), n), metrics(b[pick].sum(axis=1), n)
        for k in KEYS:
            diffs[k].append(ra[k] - rb[k])
    out = {}
    for k, parts in diffs.items():
        d = np.concatenate(parts)
        out[k] = [round(float(np.quantile(d, 0.025)), 4), round(float(np.quantile(d, 0.975)), 4)]
    return out


def mcnemar(a: np.ndarray, b: np.ndarray, rule: str) -> dict[str, Any]:
    """Exact two-sided McNemar test on document exact under `rule`."""
    col = 4 * RULES.index(rule) + 3
    only_a = int(((a[:, col] == 1) & (b[:, col] == 0)).sum())
    only_b = int(((b[:, col] == 1) & (a[:, col] == 0)).sum())
    n, k = only_a + only_b, min(only_a, only_b)
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n) if n else 1.0
    return {"only_first": only_a, "only_second": only_b, "p_two_sided": round(p, 4)}


def compare(runs: dict[str, np.ndarray], pairs: list[tuple[str, str]], rng: np.random.Generator) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for a, b in pairs:
        # differences of the unrounded rates (subtracting the rounded summaries could move a difference by one unit)
        ra = metrics(runs[a].sum(axis=0), len(runs[a]))
        rb = metrics(runs[b].sum(axis=0), len(runs[b]))
        ci = bootstrap(runs[a], runs[b], rng)
        res: dict[str, Any] = {k: {"diff": round(float(ra[k] - rb[k]), 4), "ci95": ci[k]} for k in KEYS}
        for rule in RULES:
            res[f"mcnemar_{rule}_doc_exact"] = mcnemar(runs[a], runs[b], rule)
        out[f"{a} - {b}"] = res
    return out


def load_rows(path: str) -> list[dict[str, Any]]:
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def sha256(path: str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def training_field_lines(path: str) -> set[str]:
    """Every field line of every extraction prompt in the SFT rows (the block between 'Fields:' and 'Document:')."""
    lines: set[str] = set()
    for row in load_rows(path):
        for msg in row.get("messages", []):
            text = msg.get("content") or ""
            if msg.get("role") != "user" or "\n\nFields:\n" not in text:
                continue
            block = text.split("\n\nFields:\n", 1)[1].split("\n\nDocument:\n", 1)[0]
            lines.update(x for x in block.split("\n") if x.startswith("- "))
    return lines


def overlap(items: list[dict[str, Any]], known: set[str]) -> dict[str, Any]:
    fields = [field_line(f) for it in items for f in it["fields"]]
    seen = sum(1 for x in fields if x in known)
    return {"fields": len(fields), "in_training_prompts": seen, "share": round(seen / len(fields), 4) if fields else 0}


def score_run(items: dict[str, dict], path: str, ids: list[str]) -> np.ndarray:
    replies = {r["id"]: r.get("text") or "" for r in load_rows(path)}
    missing = [i for i in ids if i not in replies]
    if missing:
        sys.exit(f"{path}: no reply for {len(missing)} items (first {missing[0]})")
    return np.array([score_doc(items[i], replies[i]) for i in ids], dtype=np.int64)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--real-items", default="")
    ap.add_argument("--real", nargs="*", default=[], help="name=replies.jsonl for the real documents")
    ap.add_argument("--exclude", default="real-0010", help="comma-separated ids left out of the 'rebuildable' view")
    ap.add_argument("--eval-items-dir", default="", help="folder with eval-s<seed>.jsonl")
    ap.add_argument("--eval", nargs="*", default=[], help="name:seed=replies.jsonl for the generated eval")
    ap.add_argument("--train", default="", help="the SFT rows (sft/train.jsonl), for the vocabulary overlap")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    known = training_field_lines(args.train) if args.train else set()
    vocab: dict[str, Any] = {}
    result: dict[str, Any] = {
        "first_computed": "2026-12-07",
        "status": "post-hoc secondary analysis (not pre-registered); the headline metric and the scorer are unchanged",
        "rules": {
            "value": "a field counts when its value is right (groundex.score's value check), whatever its evidence",
            "tolerant": "strict, with evidence compared after removing short HTML tags, '|', '*', '_' and whitespace "
            "from the quote and the document; it must still cover a labelled place",
            "bootstrap": f"paired, document-level, {BOOTSTRAP} resamples, numpy default_rng({SEED}), percentile 95%",
            "mcnemar": "exact two-sided binomial test on documents only one model gets fully right",
        },
        "inputs": {},
    }
    rng = np.random.default_rng(SEED)
    if args.real_items:
        items = {r["id"]: r for r in load_rows(args.real_items)}
        result["inputs"][Path(args.real_items).name] = sha256(args.real_items)
        excluded = {x for x in args.exclude.split(",") if x}
        views = {"all": sorted(items), "rebuildable": sorted(i for i in items if i not in excluded)}
        if known:
            vocab["real documents"] = overlap(list(items.values()), known)
        result["real"] = {}
        for view, ids in views.items():
            runs = {}
            for spec in args.real:
                name, path = spec.split("=", 1)
                runs[name] = score_run(items, path, ids)
                result["inputs"][path] = sha256(path)
            others = [n for n in runs if n not in ("base", "sft-v3")]
            pairs = [("sft-v3", "base")] + [(n, "base") for n in others] + [(n, "sft-v3") for n in others]
            result["real"][view] = {
                "documents": len(ids),
                "excluded": sorted(excluded) if view == "rebuildable" else [],
                "models": {n: summarise(m) for n, m in runs.items()},
                "differences": compare(runs, [p for p in pairs if p[0] in runs and p[1] in runs], rng),
            }
    if args.eval_items_dir:
        by_seed: dict[str, dict[str, str]] = {}
        for spec in args.eval:
            name_seed, path = spec.split("=", 1)
            name, seed = name_seed.split(":")
            by_seed.setdefault(seed, {})[name] = path
        groups: dict[str, dict[str, list[np.ndarray]]] = {"training families": {}, "eval-only families": {}}
        per_seed = {}
        for seed, paths in sorted(by_seed.items()):
            ipath = str(Path(args.eval_items_dir) / f"eval-s{seed}.jsonl")
            items = {r["id"]: r for r in load_rows(ipath)}
            result["inputs"][Path(ipath).name] = sha256(ipath)
            ids = sorted(items)
            fam = np.array([items[i]["family"] in EVAL_ONLY_FAMILIES for i in ids])
            if known:
                for label, keep in (("training families", False), ("eval-only families", True)):
                    sel = [items[i] for i, f in zip(ids, fam, strict=True) if bool(f) == keep]
                    vocab[f"eval seed {seed}, {label}"] = overlap(sel, known)
            per_seed[seed] = {}
            for name, path in paths.items():
                m = score_run(items, path, ids)
                result["inputs"][path] = sha256(path)
                per_seed[seed][name] = summarise(m)
                groups["training families"].setdefault(name, []).append(m[~fam])
                groups["eval-only families"].setdefault(name, []).append(m[fam])
        result["eval"] = {"per_seed": per_seed, "by_family_group": {}}
        for g, parts in groups.items():
            runs = {n: np.concatenate(p) for n, p in parts.items()}
            pairs = [("sft-v3", "base")] if {"sft-v3", "base"} <= set(runs) else []
            result["eval"]["by_family_group"][g] = {
                "documents": len(next(iter(runs.values()))) if runs else 0,
                "seeds": sorted(by_seed),
                "models": {n: summarise(m) for n, m in runs.items()},
                "differences": compare(runs, pairs, rng),
            }
    if known:
        result["inputs"][Path(args.train).name] = sha256(args.train)
        result["vocabulary_overlap"] = vocab
    text = json.dumps(result, indent=1)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
