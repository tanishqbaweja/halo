"""One ledger of the entry's Nebius Token Factory use, from recorded token counts at catalog prices.
Writes results/nebius_usage.json.

    python scripts/nebius_usage.py --out results/nebius_usage.json

The training-document rewrites (data/rewrite-v1 and its two pilots) saved every reply with its token usage; the
per-call counts are in results/runs/20261211-nebius-usage/rewrite-calls.jsonl and the prices (Token Factory's model
list, 2026-12-11) in catalog-prices.json beside it. The three checks that ran on Token Factory computed their own costs
from recorded tokens at the same prices; their results files are read as they are. Prices are upper bounds: cached
prompt tokens are billed lower and are not discounted here. The 657 reworded field definitions
(20261207-evidence) did not save token counts and are not in the total.
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "results" / "runs" / "20261211-nebius-usage"
DEFINER = "openai/gpt-oss-120b"  # the field writer of 20261210-apps-panel and 20261211-business-docs
# (results file, path of its Token Factory cost in USD, what ran)
CHECKS = [
    (
        "results/apps_panel.json",
        ("token_factory_cost_usd", "total"),
        "20261210-apps-panel: the definer (gpt-oss-120b) on the scraped pages and three judges on 41 public documents",
    ),
    (
        "results/judge_calibration.json",
        ("token_factory_cost_usd",),
        "20261210-judge-calibration: the same three judges against the labels of the 22 specimen forms",
    ),
    (
        "results/extra_labels.json",
        ("cost_usd", "nemotron"),
        "20261211-extra-labels: Nemotron-3-Ultra labelling the 41 public documents and the 22 forms",
    ),
]


def rewrite_costs(calls: list[dict], prices: dict[str, list[float]]) -> dict:
    """Tokens and cost of the rewrite calls, by model, at the given prices (USD per million tokens)."""
    by = collections.defaultdict(lambda: {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
    for c in calls:
        b = by[c["model"]]
        b["calls"] += 1
        b["prompt_tokens"] += c["prompt_tokens"]
        b["completion_tokens"] += c["completion_tokens"]
    for m, b in by.items():
        p_in, p_out = prices[m]
        b["cost_usd"] = round((b["prompt_tokens"] * p_in + b["completion_tokens"] * p_out) / 1e6, 4)
    return dict(sorted(by.items()))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    prices = json.loads((RUN / "catalog-prices.json").read_text(encoding="utf-8"))["prices_per_million"]
    calls = [json.loads(x) for x in (RUN / "rewrite-calls.jsonl").read_text(encoding="utf-8").splitlines() if x]
    rewrites = rewrite_costs(calls, prices)
    rw_total = round(sum(b["cost_usd"] for b in rewrites.values()), 4)
    checks = []
    for path, keys, what in CHECKS:
        v = json.loads((ROOT / path).read_text(encoding="utf-8"))
        for k in keys:
            v = v[k]
        checks.append({"what": what, "file": path, "cost_usd": round(float(v), 4)})
    # the paused 20261211-business-docs check: its field writer's replies, with their recorded tokens
    path = "results/runs/20261211-business-docs/definer-replies.jsonl"
    usage = [json.loads(x).get("usage") or {} for x in (ROOT / path).read_text(encoding="utf-8").splitlines() if x]
    p_in, p_out = prices[DEFINER]
    tok_in, tok_out = sum(u.get("prompt_tokens", 0) for u in usage), sum(u.get("completion_tokens", 0) for u in usage)
    checks.append(
        {
            "what": f"20261211-business-docs (paused): the field writer ({DEFINER}) on {len(usage)} scraped pages",
            "file": path,
            "prompt_tokens": tok_in,
            "completion_tokens": tok_out,
            "cost_usd": round((tok_in * p_in + tok_out * p_out) / 1e6, 4),
        }
    )
    total = round(rw_total + sum(c["cost_usd"] for c in checks), 4)
    out = {
        "what": "The entry's Nebius Token Factory use, from recorded token counts at catalog prices (upper bounds)",
        "prices": "results/runs/20261211-nebius-usage/catalog-prices.json",
        "rewrites": {
            "what": "training-document rewrites (data/rewrite-v1, 1,036 sent and 841 kept) and their two pilots",
            "calls": len(calls),
            "by_model": rewrites,
            "cost_usd": rw_total,
        },
        "checks": checks,
        "total_usd": total,
        "not_recorded": "the 657 reworded field definitions of 20261207-evidence (gpt-oss-120b) saved no token counts",
    }
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"rewrites ${rw_total} ({len(calls)} calls); checks ${round(total - rw_total, 4)}; total ${total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
