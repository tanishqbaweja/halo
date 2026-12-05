"""Per-profile outcome counts of one checkpoint's replies on the probe set (standard + hard items).

    python -m groundex.probe_report --items probe.jsonl --replies replies.jsonl [--baseline base-replies.jsonl]

Hallucination rate = filled answers on absent fields / absent fields; with --baseline, a paired bootstrap 95% interval
of the difference (resampling items, the same items for both checkpoints).
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from typing import Any

from .score import score_item


def _load(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def per_item(items: dict, replies: list) -> dict[str, Counter]:
    out = {}
    for r in replies:
        it = items[r["id"]]
        res = score_item(it, r.get("text") or "")
        c = Counter(f["outcome"] for f in res["fields"])
        c["exact"] = int(res["exact"])
        out[r["id"]] = c
    return out


def summary(counts: dict[str, Counter], ids: list[str]) -> dict[str, Any]:
    t = Counter()
    for i in ids:
        t.update(counts[i])
    absent = t["hallucinated"] + t["correct_null"]
    stated = t["correct"] + t["missed"] + t["wrong_value"] + t["bad_evidence"]
    return {
        "items": len(ids),
        "absent": absent,
        "fills": t["hallucinated"],
        "hallucination_rate": round(t["hallucinated"] / absent, 5) if absent else None,
        "missed": t["missed"],
        "wrong_value": t["wrong_value"],
        "bad_evidence": t["bad_evidence"],
        "miss_rate": round(t["missed"] / stated, 5) if stated else None,
        "doc_exact": round(t["exact"] / len(ids), 4) if ids else None,
    }


def boot_diff(a: dict, b: dict, ids: list[str], reps: int = 2000, seed: int = 0) -> list[float]:
    rng = random.Random(seed)
    diffs = []
    for _ in range(reps):
        s = [ids[rng.randrange(len(ids))] for _ in ids]
        fa = sum(a[i]["hallucinated"] for i in s)
        fb = sum(b[i]["hallucinated"] for i in s)
        absent = sum(a[i]["hallucinated"] + a[i]["correct_null"] for i in s)
        diffs.append((fa - fb) / absent)
    diffs.sort()
    return [round(diffs[int(0.025 * reps)], 5), round(diffs[int(0.975 * reps)], 5)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--replies", required=True)
    ap.add_argument("--baseline", default="")
    args = ap.parse_args(argv)
    items = {it["id"]: it for it in _load(args.items)}
    counts = per_item(items, _load(args.replies))
    groups = {
        "all": sorted(counts),
        "standard": sorted(i for i in counts if "-hard-" not in i),
        "hard": sorted(i for i in counts if "-hard-" in i),
    }
    report = {k: summary(counts, v) for k, v in groups.items()}
    if args.baseline:
        base = per_item(items, _load(args.baseline))
        for k, v in groups.items():
            v = [i for i in v if i in base]
            report[k]["baseline"] = summary(base, v)
            report[k]["hallucination_diff_ci95"] = boot_diff(counts, base, v)
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
