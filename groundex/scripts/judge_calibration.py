"""The open-judge panel where labels exist (EXPERIMENTS.md: 20261210-judge-calibration).

    python scripts/judge_calibration.py --items <22 real items.jsonl> \
        --base results/runs/20261205-eval-real/replies-base.jsonl \
        --groundex results/runs/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl \
        --verdicts results/runs/20261210-judge-calibration/verdicts.jsonl --out results/judge_calibration.json

The verdicts come from `scripts/apps_panel.py judge` (same judges, prompt and settings as 20261210-apps-panel). Each
field of each reply also gets the code outcome from groundex.score.score_item on the labels, mapped to the judge
verdicts. Primary: agreement on fully right (correct or correct_null) between the judges' majority (at least 2 of 3)
and the code; a field with only two valid verdicts that split is counted and left out.
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from apps_panel import JUDGES, PRICES, VERDICTS, by_model, cohen, jsonl, replies  # noqa: E402

from groundex.score import score_item  # noqa: E402

CODE_TO_VERDICT = {
    "correct": "correct",
    "correct_null": "correct_null",
    "bad_evidence": "quote_not_in_document",
    "wrong_value": "wrong_value",
    "missed": "missed",
    "hallucinated": "answered_not_stated",
}
MODELS = ("base", "groundex")


def fully(v: str) -> bool:
    return v in ("correct", "correct_null")


def agreement(pairs: list[tuple[bool, bool]]) -> dict[str, Any]:
    """pairs: (judge says fully right, code says fully right)."""
    n = len(pairs)
    if not n:
        return {"fields": 0}
    pos = [j for j, c in pairs if c]
    neg = [j for j, c in pairs if not c]
    return {
        "fields": n,
        "agree": sum(j == c for j, c in pairs),
        "accuracy": round(sum(j == c for j, c in pairs) / n, 4),
        "cohen_kappa": cohen([str(j) for j, _ in pairs], [str(c) for _, c in pairs]),
        "code_fully_right": len(pos),
        "judged_fully_right_of_those": sum(pos),
        "share_of_code_fully_right_judged_fully_right": round(sum(pos) / len(pos), 4) if pos else None,
        "code_not_fully_right": len(neg),
        "judged_not_fully_right_of_those": sum(not j for j in neg),
        "share_of_code_not_fully_right_judged_not_fully_right": round(sum(not j for j in neg) / len(neg), 4)
        if neg
        else None,
    }


def shares_ci(per_doc: dict[str, dict[str, list[int]]], docs: list[str]) -> dict[str, Any]:
    rng = random.Random(7)

    def share(sample: list[str], m: str) -> float:
        a = sum(per_doc[d][m][0] for d in sample)
        b = sum(per_doc[d][m][1] for d in sample)
        return a / b if b else 0.0

    diffs = sorted(
        share(s, "groundex") - share(s, "base") for s in ([rng.choice(docs) for _ in docs] for _ in range(10000))
    )
    return {
        "shares": {m: round(share(docs, m), 4) for m in MODELS},
        "counts": {m: [sum(per_doc[d][m][0] for d in docs), sum(per_doc[d][m][1] for d in docs)] for m in MODELS},
        "difference": round(share(docs, "groundex") - share(docs, "base"), 4),
        "ci95": [round(diffs[249], 4), round(diffs[9749], 4)],
        "resamples": 10000,
        "unit": "document",
        "seed": 7,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--groundex", required=True)
    ap.add_argument("--verdicts", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    items = jsonl(args.items)
    reps = {"base": replies(args.base), "groundex": replies(args.groundex)}
    recs = jsonl(args.verdicts)
    docs = [it["id"] for it in items]

    code: dict[tuple[str, str, str], str] = {}
    for it in items:
        for m in MODELS:
            for f in score_item(it, reps[m][it["id"]])["fields"]:
                code[(it["id"], m, f["name"])] = CODE_TO_VERDICT[f["outcome"]]

    votes: dict[tuple[str, str, str], dict[str, str]] = collections.defaultdict(dict)
    reasons: dict[tuple[str, str, str], dict[str, str]] = collections.defaultdict(dict)
    calls = {"valid": 0, "no_verdict": 0}
    usage = {j: [0, 0] for j in JUDGES}
    for r in recs:
        for a in r.get("attempts", []):
            u = a.get("usage") or {}
            usage[r["judge"]][0] += u.get("prompt_tokens", 0)
            usage[r["judge"]][1] += u.get("completion_tokens", 0)
        if not r.get("verdicts"):
            calls["no_verdict"] += 1
            continue
        calls["valid"] += 1
        who = {"reply 1": r["order"][0], "reply 2": r["order"][1]}
        for (m, f), v in by_model(r).items():
            votes[(r["doc"], m, f)][r["judge"]] = v
        for v in r["verdicts"]:
            reasons[(r["doc"], who[v["reply"]], v["field"])][r["judge"]] = v["reason"]

    # majority on fully right (at least 2 of the valid verdicts), and on the six verdicts
    maj_full: dict[tuple[str, str, str], bool | None] = {}
    maj_six: dict[tuple[str, str, str], str | None] = {}
    for k in code:
        vs = votes.get(k, {})
        f = [fully(v) for v in vs.values()]
        yes, no = sum(f), len(f) - sum(f)
        maj_full[k] = True if yes >= 2 else False if no >= 2 else None
        top = collections.Counter(vs.values()).most_common(1)
        maj_six[k] = top[0][0] if top and top[0][1] >= 2 else None

    decided = [k for k in code if maj_full[k] is not None]
    out: dict[str, Any] = {
        "what": "the three open judges of 20261210-apps-panel against the labels of the 22 real documents (20261210-"
        "judge-calibration); code outcome from groundex.score on the published labels",
        "documents": len(docs),
        "fields_per_model": sum(len(it["fields"]) for it in items),
        "judge_calls": calls,
        "majority": {
            "fully_right": agreement([(maj_full[k], fully(code[k])) for k in decided]),
            "no_majority": len(code) - len(decided),
            "by_model": {m: agreement([(maj_full[k], fully(code[k])) for k in decided if k[1] == m]) for m in MODELS},
        },
        "per_judge": {},
    }
    for j in JUDGES:
        pairs = [(fully(votes[k][j]), fully(code[k])) for k in code if j in votes.get(k, {})]
        six = [(votes[k][j], code[k]) for k in code if j in votes.get(k, {})]
        out["per_judge"][j] = {
            "fully_right": agreement(pairs),
            "six_verdicts_agree": sum(a == b for a, b in six),
            "six_verdicts_fields": len(six),
        }
    six_dec = [k for k in code if maj_six[k] is not None]
    out["majority"]["six_verdicts"] = {
        "fields_with_a_majority": len(six_dec),
        "agree": sum(maj_six[k] == code[k] for k in six_dec),
        "accuracy": round(sum(maj_six[k] == code[k] for k in six_dec) / len(six_dec), 4) if six_dec else None,
        "cohen_kappa": cohen([maj_six[k] for k in six_dec], [code[k] for k in six_dec]) if six_dec else None,
        "confusion_code_to_majority": {
            c: dict(collections.Counter(maj_six[k] for k in six_dec if code[k] == c)) for c in VERDICTS
        },
    }
    # each model's fully-right share, by the majority and by the code, on the same decided fields
    per_doc_j = {d: {m: [0, 0] for m in MODELS} for d in docs}
    per_doc_c = {d: {m: [0, 0] for m in MODELS} for d in docs}
    for k in decided:
        d, m, _f = k
        per_doc_j[d][m][0] += bool(maj_full[k])
        per_doc_j[d][m][1] += 1
        per_doc_c[d][m][0] += fully(code[k])
        per_doc_c[d][m][1] += 1
    out["fully_right_share"] = {"by_judges": shares_ci(per_doc_j, docs), "by_code": shares_ci(per_doc_c, docs)}
    out["disagreements"] = [
        {
            "doc": k[0],
            "model": k[1],
            "field": k[2],
            "code": code[k],
            "votes": votes[k],
            "reasons": reasons.get(k, {}),
        }
        for k in decided
        if maj_full[k] != fully(code[k])
    ]
    out["token_factory_cost_usd"] = round(
        sum((usage[j][0] * PRICES[j][0] + usage[j][1] * PRICES[j][1]) / 1e6 for j in JUDGES), 4
    )
    out["tokens"] = {j: {"prompt": usage[j][0], "completion": usage[j][1]} for j in JUDGES}
    Path(args.out).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("judge_calls", "token_factory_cost_usd")}, indent=1))
    print(json.dumps(out["majority"]["fully_right"], indent=1))
    print(json.dumps(out["fully_right_share"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
