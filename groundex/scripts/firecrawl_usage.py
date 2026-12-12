"""One ledger of the entry's Firecrawl use, from the team's credit balance. Writes results/firecrawl_usage.json.

    python scripts/firecrawl_usage.py --env <path to .env> --out results/firecrawl_usage.json

Firecrawl reports the team's remaining credits (11,000 at the start: the plan's 1,000 and 10,000 granted). The earlier
readings below were taken before and after each piece of work and logged then (results/EXPERIMENTS.md and the budget
ledger); this script adds a reading taken now and splits the credits used into the intervals between readings. The API
key is read from the .env file and is never printed or written.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

START = 11_000
# (IST time of the reading, credits left, where it was logged, what used the credits since the previous reading)
READINGS = [
    ("2026-12-04", START, "the team's starting balance (plan 1,000 + 10,000 granted)", ""),
    (
        "2026-12-05 22:06",
        10_817,
        "EXPERIMENTS.md, Platform usage (22:06)",
        "scrapes of the 24 specimen forms (22 kept) and the pointer-rebuild tests",
    ),
    (
        "2026-12-07 13:39",
        10_562,
        "BUDGET.md ledger, actuals of 2026-12-07 13:39 (after 20261207-public-docs)",
        "searches and 18 scrapes for the first judged check (14 public documents kept)",
    ),
    (
        "2026-12-10 13:05",
        10_272,
        "BUDGET.md ledger, after 20261210-apps-panel",
        "58 searches and 45 scrapes for the larger judged check (27 documents kept)",
    ),
    (
        "2026-12-10 19:08",
        10_256,
        "BUDGET.md ledger, D36",
        "the first tests of the showcase's URL fetch (Firecrawl through Lovable Cloud)",
    ),
    (
        "2026-12-11 15:21",
        10_125,
        "EXPERIMENTS.md, 20261211-business-docs status",
        "the paused 20261211-business-docs check (30 searches, 38 scrapes) and showcase fetches",
    ),
    (
        "2026-12-11 20:05",
        10_124,
        "EXPERIMENTS.md, 20261211-real-rebuild-v2",
        "the pointer rebuild re-checked on Firecrawl's v2 API (one scrape)",
    ),
]
SINCE_LAST = "visitors' fetches on the showcase's Try it page (at most 100 credits a day)"


def credits_left(env_file: Path) -> int:
    key = ""
    for line in env_file.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == "FIRECRAWL_API_KEY":
            key = value.strip().strip('"').strip("'")
    if not key:
        raise SystemExit("FIRECRAWL_API_KEY is not in the .env file")
    req = urllib.request.Request(
        "https://api.firecrawl.dev/v2/team/credit-usage", headers={"Authorization": f"Bearer {key}"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8")).get("data") or {}
    left = data.get("remainingCredits", data.get("remaining_credits"))
    if left is None:
        raise SystemExit(f"no remaining-credits field in Firecrawl's answer: {sorted(data)}")
    return int(left)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--env", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    left = credits_left(Path(args.env))
    stamp = time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 5.5 * 3600))
    rows = [*READINGS, (stamp, left, "this script, Firecrawl's team credit-usage endpoint", SINCE_LAST)]
    intervals = [
        {"from_ist": a[0], "to_ist": b[0], "credits": a[1] - b[1], "what": b[3], "reading_source": b[2]}
        for a, b in zip(rows, rows[1:], strict=False)
    ]
    out = {
        "what": "The entry's Firecrawl use: the team's credit balance at each logged reading, split by interval",
        "readings": [{"ist": r[0], "credits_left": r[1], "source": r[2]} for r in rows],
        "intervals": intervals,
        "credits_used": START - left,
        "evaluations_to_2026_12_10": START - 10_272,
        "read_at_ist": stamp,
        "cap_credits": 3_000,
    }
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"credits_used": out["credits_used"], "read_at_ist": stamp}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
