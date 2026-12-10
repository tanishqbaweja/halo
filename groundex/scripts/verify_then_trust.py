"""Verify-then-trust (results/EXPERIMENTS.md, 20261210-verify-then-trust): can the quotes replace review?

    python scripts/verify_then_trust.py --set seed4=<items> --set real=<items> --set sroie=<items> \
        --run base:seed4=<replies> --run groundex:seed4=<replies> ... [--distinct sroie] [--runs-root results/runs] \
        --out results/verify_then_trust.json

A user accepts an extracted value without looking only when code can verify it without labels, and sends every
other answered field to a person. The check is arm A's citation reward applied per field (groundex/rewards.py
`_quoted_verbatim` and `_value_in_evidence`): the evidence is a verbatim quote of the document that carries the
value. It never reads the gold labels. A field is answered when the reply gives a non-null value (an unparseable
reply answers none). The gold labels then say which answered values are right (groundex.score.value_matches); any
value for a field the document does not state is wrong.

Measures per model and set: acceptance rate (accepted / answered), precision of the accepted values (right among
accepted) and catch rate (wrong answered values that were not accepted / wrong answered values), with groundex -
base differences and paired document-bootstrap 95% intervals (10,000 resamples, numpy seed 7, one stream per set).
--distinct <set> adds the set's distinct items (ids without a "(n)" copy suffix) as "<set>-distinct".

Post hoc (added after the results, not registered): `wrong_accepted_kinds` sorts the accepted wrong values of
string fields by how they differ from the label (one inside the other after loose_key: cut at another point;
difflib ratio >= 0.85: a few characters; otherwise another text) and dates by whether day and month are swapped;
each interval records how many of the 10,000 resamples had both rates defined.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.rewards import _quoted_verbatim, _value_in_evidence  # noqa: E402
from groundex.score import compact_map, parse_reply, read_prediction, value_matches  # noqa: E402
from groundex.secondary import BOOTSTRAP, load_rows, sha256  # noqa: E402
from groundex.text import loose_key  # noqa: E402

COPY = re.compile(r"\(\d+\)$")  # a copy of another item (scripts/sroie_posthoc.py)
COLS = ["answered", "accepted", "accepted_right", "wrong", "caught"]


def field_checks(item: dict[str, Any], reply: str) -> list[tuple[bool, bool]]:
    """(accepted, right) for every answered field of one reply."""
    return [(a, r) for _, a, r in named_checks(item, reply)]


def named_checks(item: dict[str, Any], reply: str) -> list[tuple[str, bool, bool]]:
    """(field name, accepted, right) for every answered field of one reply."""
    obj = parse_reply(reply)
    compact_doc = compact_map(item["document"])[0]
    out = []
    for f in item["fields"]:
        value, evidence = read_prediction(obj, f["name"])
        if value is None:
            continue
        gold = item["gold"][f["name"]]
        right = gold is not None and value_matches(f["type"], value, gold["value"])
        accepted = _quoted_verbatim(evidence, compact_doc) and _value_in_evidence(
            f["type"], value, evidence, f.get("options")
        )
        out.append((f["name"], bool(accepted), bool(right)))
    return out


def kind(ftype: str, value: Any, gold: Any) -> str:
    """Post hoc: how an accepted wrong value differs from the label."""
    if gold is None:
        return "value for an unstated field"
    if ftype == "date":
        v, g = str(value), str(gold)
        swapped = len(v) == len(g) == 10 and v[:4] == g[:4] and v[5:7] == g[8:10] and v[8:10] == g[5:7]
        return "day and month swapped" if swapped else "another date"
    if ftype == "string":
        p, g = loose_key(str(value)), loose_key(str(gold))
        if p and g and (p in g or g in p):
            return "cut at another point"
        return "a few characters" if difflib.SequenceMatcher(None, p, g).ratio() >= 0.85 else "another text"
    return "another number"


def doc_counts(item: dict[str, Any], reply: str) -> list[int]:
    checks = field_checks(item, reply)
    return [
        len(checks),
        sum(a for a, _ in checks),
        sum(a and r for a, r in checks),
        sum(not r for _, r in checks),
        sum((not r) and (not a) for a, r in checks),
    ]


def rates(c: np.ndarray) -> dict[str, np.ndarray]:
    """Rates from summed counts; c has COLS on its last axis. A rate with a zero denominator is nan."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return {
            "acceptance_rate": np.where(c[..., 0] > 0, c[..., 1] / c[..., 0], np.nan),
            "precision": np.where(c[..., 1] > 0, c[..., 2] / c[..., 1], np.nan),
            "catch_rate": np.where(c[..., 3] > 0, c[..., 4] / c[..., 3], np.nan),
        }


def _round(x: float) -> float | None:
    return None if np.isnan(x) else round(float(x), 4)


def summary(c: np.ndarray) -> dict[str, Any]:
    tot = c.sum(axis=0)
    out: dict[str, Any] = {k: int(v) for k, v in zip(COLS, tot, strict=True)} | {"documents": int(len(c))}
    out["wrong_accepted"] = int(tot[1] - tot[2])
    return out | {k: _round(v) for k, v in rates(tot).items()}


def paired_diff(a: np.ndarray, b: np.ndarray, rng: np.random.Generator) -> dict[str, Any]:
    """groundex (a) - base (b) for each rate, with a paired document bootstrap."""
    point = {
        k: rates(a.sum(axis=0))[k] - rates(b.sum(axis=0))[k] for k in ("acceptance_rate", "precision", "catch_rate")
    }
    n = len(a)
    idx = rng.integers(0, n, size=(BOOTSTRAP, n))
    ra, rb = rates(a[idx].sum(axis=1)), rates(b[idx].sum(axis=1))
    out = {}
    for k, v in point.items():
        d = ra[k] - rb[k]
        d = d[~np.isnan(d)]
        ci = [round(float(np.percentile(d, 2.5)), 4), round(float(np.percentile(d, 97.5)), 4)] if len(d) else None
        out[k] = {"diff": _round(v), "ci95": ci, "resamples": int(len(d))}
    return out


def _where(path: str, root: str | None) -> str:
    if root:
        try:
            return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            pass
    return Path(path).name


def one_set(items_path: str, replies: dict[str, str], keep, root: str | None) -> dict[str, Any]:
    rows = load_rows(items_path)
    items = [r for r in rows if keep(r["id"])]
    counts, by_field, by_kind = {}, {}, {}
    for m, path in replies.items():
        got = {r["id"]: r.get("text") or "" for r in load_rows(path)}
        missing = [it["id"] for it in items if it["id"] not in got]
        if missing:
            sys.exit(f"{path}: no reply for {len(missing)} items (first {missing[0]})")
        counts[m] = np.array([doc_counts(it, got[it["id"]]) for it in items], dtype=np.int64)
        slips: dict[str, int] = {}
        kinds: dict[str, dict[str, int]] = {}
        for it in items:
            obj = parse_reply(got[it["id"]])
            types = {f["name"]: f["type"] for f in it["fields"]}
            for name, a, r in named_checks(it, got[it["id"]]):
                if a and not r:
                    slips[name] = slips.get(name, 0) + 1
                    gold = it["gold"][name]
                    k = kind(types[name], read_prediction(obj, name)[0], gold["value"] if gold else None)
                    kinds.setdefault(name, {})[k] = kinds.setdefault(name, {}).get(k, 0) + 1
        by_field[m] = dict(sorted(slips.items(), key=lambda kv: -kv[1]))
        by_kind[m] = {f: dict(sorted(v.items(), key=lambda kv: -kv[1])) for f, v in kinds.items()}
    out = {
        "items": len(items),
        "items_file": Path(items_path).name,
        "items_sha256": sha256(items_path),
        "replies": {m: _where(p, root) for m, p in replies.items()},
        "models": {
            m: summary(c) | {"wrong_accepted_by_field": by_field[m], "wrong_accepted_kinds": by_kind[m]}
            for m, c in counts.items()
        },
    }
    if "groundex" in counts and "base" in counts:
        out["groundex_minus_base"] = paired_diff(counts["groundex"], counts["base"], np.random.default_rng(7))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", action="append", required=True, help="name=items.jsonl")
    ap.add_argument("--run", action="append", required=True, help="model:set=replies.jsonl[.gz]")
    ap.add_argument("--distinct", action="append", default=[], help="also score this set's distinct items")
    ap.add_argument("--runs-root", help="record reply paths under this folder")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    item_sets = dict(x.split("=", 1) for x in args.set)
    runs: dict[str, dict[str, str]] = {}
    for x in args.run:
        key, path = x.split("=", 1)
        model, s = key.split(":")
        runs.setdefault(s, {})[model] = path
    sets = {s: one_set(p, runs[s], lambda _i: True, args.runs_root) for s, p in item_sets.items()}
    for s in args.distinct:
        sets[f"{s}-distinct"] = one_set(item_sets[s], runs[s], lambda i: not COPY.search(i), args.runs_root)
    out = {
        "what": "verify-then-trust: answered fields accepted without review when arm A's label-free citation check "
        "passes (a verbatim quote of the document that carries the value), scored against the gold labels",
        "registration": "results/EXPERIMENTS.md, 20261210-verify-then-trust (registered 2026-12-10 06:06 IST in commit "
        "ae3bbf32, before any number was computed)",
        "sets": sets,
    }
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                s: {
                    m: {k: v[k] for k in ("acceptance_rate", "precision", "catch_rate")}
                    for m, v in d["models"].items()
                }
                for s, d in sets.items()
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
