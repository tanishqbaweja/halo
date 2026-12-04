"""Reward-level analysis of the White Circle study on sampled train replies (labels known): no training needed.

    python -m groundex.wc_study --items items.jsonl --samples samples.jsonl --wc-scored raw-scored.jsonl \
        --weights 0.5,1,2 --out report.json

1. White Circle as a detector, on distinct replies: false-flag rate on replies our scorer finds fully right, recall on
   replies that fill a field the document does not state (by kind: a copy of another requested field's value and
   line, which code catches, or another line, which it cannot), with Wilson 95% intervals.
2. What each arm's reward teaches: in groups holding both a fill and an honest reply (no fill), the mean advantage
   of the fills (Halo's z_norm, as trained; quantile_norm on request) under A = citation, B = citation + w x White Circle, C = gold F1, and the
   share of such groups where a fill ranks above every honest reply.
3. The weight: pairwise-order agreement with gold F1 for each w, chosen on one half of the groups (by a hash of the
   item id) and reported on the other half. Labels set only this one number.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from typing import Any

import numpy as np
from scipy import stats

from .grpo_rows import wc_scores
from .rewards import citation, gold_f1
from .score import parse_reply, read_prediction, score_item


def _load(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def quantile_norm(rewards: list[float]) -> np.ndarray:
    r = np.asarray(rewards, dtype=np.float64)
    return stats.norm.ppf((stats.rankdata(r) - 0.5) / len(r))


def z_norm(rewards: list[float]) -> np.ndarray:
    """Halo's z_norm (ddof 1, eps 1e-4), clipped to [-10, 10] as the trainer clips advantages."""
    r = np.asarray(rewards, dtype=np.float64)
    sd = np.std(r, ddof=1) if len(r) > 1 else 1.0
    return np.clip((r - r.mean()) / (sd + 1e-4), -10, 10)


ADVANTAGES = {"z_norm": z_norm, "quantile_norm": quantile_norm}


def wilson(k: int, n: int) -> list[float]:
    if n == 0:
        return [0.0, 0.0]
    p, z = k / n, 1.96
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def _half(item_id: str) -> int:
    return int(hashlib.sha256(item_id.encode()).hexdigest(), 16) % 2


def reply_facts(item: dict[str, Any], text: str) -> dict[str, Any]:
    """Labels of one reply from our scorer: exact, filled fields (and whether each copies another answered field's
    value and evidence pair, which code can catch)."""
    r = score_item(item, text)
    obj = parse_reply(text)
    pairs: dict[str, tuple] = {}
    for f in item["fields"]:
        v, e = read_prediction(obj, f["name"])
        if v is not None:
            pairs[f["name"]] = (json.dumps(v, sort_keys=True), " ".join(str(e).split()))
    fills, copies = [], 0
    for f in r["fields"]:
        if f["outcome"] == "hallucinated":
            fills.append(f["name"])
            if any(n != f["name"] and p == pairs.get(f["name"]) for n, p in pairs.items()):
                copies += 1
    return {"exact": r["exact"], "keys_ok": r["keys_ok"], "fills": len(fills), "copies": copies}


def analyse(items: dict, samples: list, wc: dict, sent: set, weights: list[float],
            advantage: str = "z_norm") -> dict[str, Any]:
    adv_fn = ADVANTAGES[advantage]
    detector = {"clean": [0, 0], "fill_any": [0, 0], "fill_copy_only": [0, 0], "fill_other_line": [0, 0]}
    groups = []
    for s in samples:
        item = items[s["id"]]
        if item["id"] not in sent:
            continue
        texts = [t for t in s["completions"] if t is not None and t.strip()]
        rows = []
        for t in texts:
            w = wc.get((item["id"], t))
            if w is None:
                rows = None
                break
            rows.append({"text": t, "wc": w, "cit": citation(item, t), "gold": gold_f1(item, t),
                         **reply_facts(item, t)})
        if not rows:
            continue
        for t in dict.fromkeys(texts):  # the detector table counts distinct replies (one verdict each)
            row = next(x for x in rows if x["text"] == t)
            flagged = row["wc"] < 1.0
            if row["exact"]:
                detector["clean"][0] += flagged
                detector["clean"][1] += 1
            if row["fills"]:
                detector["fill_any"][0] += flagged
                detector["fill_any"][1] += 1
                kind = "fill_copy_only" if row["copies"] == row["fills"] else "fill_other_line"
                detector[kind][0] += flagged
                detector[kind][1] += 1
        groups.append((item["id"], rows))

    def det(name: str) -> dict[str, Any]:
        k, n = detector[name]
        return {"flagged": k, "n": n, "rate": round(k / n, 3) if n else None, "ci95": wilson(k, n)}

    report: dict[str, Any] = {"groups": len(groups), "detector": {k: det(k) for k in detector}}
    arms = {"A_citation": lambda x: x["cit"], "C_gold": lambda x: x["gold"]}
    for w in weights:
        arms[f"B_w{w:g}"] = (lambda w: lambda x: x["cit"] + w * x["wc"])(w)
    adv: dict[str, Any] = {}
    for name, fn in arms.items():
        fill_adv, top, mixed = [], 0, 0
        for _, rows in groups:
            if not any(x["fills"] for x in rows) or all(x["fills"] for x in rows):
                continue
            mixed += 1
            a = adv_fn([fn(x) for x in rows])
            fa = [a[i] for i, x in enumerate(rows) if x["fills"]]
            ha = [a[i] for i, x in enumerate(rows) if not x["fills"]]
            fill_adv.append(float(np.mean(fa)))
            top += int(max(fa) > max(ha))
        adv[name] = {"mixed_groups": mixed, "mean_fill_advantage": round(float(np.mean(fill_adv)), 3) if fill_adv else None,
                     "groups_fill_ranks_top": top}
    report["fill_advantage"] = {"advantage": advantage, **adv}
    agreement: dict[str, Any] = {}
    for w in weights:
        res = {0: [0, 0], 1: [0, 0]}
        for iid, rows in groups:
            h = _half(iid)
            for i in range(len(rows)):
                for j in range(i + 1, len(rows)):
                    g = rows[i]["gold"] - rows[j]["gold"]
                    if abs(g) < 1e-9:
                        continue
                    b = (rows[i]["cit"] + w * rows[i]["wc"]) - (rows[j]["cit"] + w * rows[j]["wc"])
                    res[h][0] += int((g > 0) == (b > 0) and abs(b) > 1e-9)
                    res[h][1] += 1
        agreement[f"w{w:g}"] = {f"half{h}": round(res[h][0] / res[h][1], 4) if res[h][1] else None for h in res}
    a_agree = {0: [0, 0], 1: [0, 0]}
    for iid, rows in groups:
        h = _half(iid)
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                g = rows[i]["gold"] - rows[j]["gold"]
                if abs(g) < 1e-9:
                    continue
                c = rows[i]["cit"] - rows[j]["cit"]
                a_agree[h][0] += int((g > 0) == (c > 0) and abs(c) > 1e-9)
                a_agree[h][1] += 1
    agreement["A_citation"] = {f"half{h}": round(a_agree[h][0] / a_agree[h][1], 4) if a_agree[h][1] else None
                               for h in a_agree}
    best = max(weights, key=lambda w: agreement[f"w{w:g}"]["half0"] or 0)
    report["pairwise_agreement_with_gold"] = agreement
    report["chosen_weight"] = {"w": best, "chosen_on": "half0", "check_on_half1": agreement[f"w{best:g}"]["half1"]}
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--samples", required=True)
    ap.add_argument("--wc-scored", required=True)
    ap.add_argument("--weights", default="0.5,1,2")
    ap.add_argument("--advantage", default="z_norm", choices=sorted(ADVANTAGES))
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    items = {it["id"]: it for it in _load(args.items)}
    wc, sent = wc_scores(args.wc_scored)
    report = analyse(items, _load(args.samples), wc, sent, [float(w) for w in args.weights.split(",")],
                     args.advantage)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
