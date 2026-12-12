"""One ledger of the entry's OpenRouter use, from the key's own usage readings. Writes results/openrouter_usage.json.

    python scripts/openrouter_usage.py --env <path to .env> --out results/openrouter_usage.json

OpenRouter reports one running total per key (its key endpoint, in US dollars); the entry used one key. The earlier
readings below were taken before and after each piece of work and logged then (results/EXPERIMENTS.md); this script
adds a reading taken now and splits the total into the intervals between readings. The key itself is read from the
.env file and is never printed or written.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

# (IST time of the reading, key usage in USD, where it was logged, what ran since the previous reading)
READINGS = [
    ("2026-12-04 15:30", 0.0, "BUDGET.md ledger: the key, made for this entry, first called then", ""),
    (
        "2026-12-05 22:06",
        2.48,
        "EXPERIMENTS.md, Platform usage (22:06)",
        "Claude Sonnet 5.5 reference scores (a 20-item pilot, seed 1's first 100 documents, the 22 forms) and the dropped "
        "Mistral Large 4.0 attempt (about $0.70 of this, logged with the early reference runs)",
    ),
    (
        "2026-12-10 18:46",
        3.27,
        "BUDGET.md ledger, before 20261210-api-references",
        "Gemini 3.1 Pro's blind labelling of the 22 specimen forms (20261210-label-audit)",
    ),
    (
        "2026-12-10 18:46",
        4.85,
        "BUDGET.md ledger, after 20261210-api-references",
        "ten API models on the 22 forms and seed 4 (20261210-api-references; $1.58 by the replies' own cost)",
    ),
    (
        "2026-12-11 03:56",
        6.99,
        "BUDGET.md ledger, after 20261211-extra-labels",
        "Gemini 3.1 Pro labels the 41 public documents (20261211-extra-labels; $2.14 by the replies' own cost)",
    ),
]
SINCE_LAST = (
    "the showcase's DeepSeek-V4.1-Flash requests for documents the quote check flags (a Lovable Cloud route; at most "
    "50 requests a day and 500 in all, about $0.0004 each)"
)


def key_usage(env_file: Path) -> dict:
    key = ""
    for line in env_file.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == "OPENROUTER_API_KEY":
            key = value.strip().strip('"').strip("'")
    if not key:
        raise SystemExit("OPENROUTER_API_KEY is not in the .env file")
    last: Exception | None = None
    for url in ("https://openrouter.ai/api/v1/key", "https://openrouter.ai/api/v1/auth/key"):
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8")).get("data") or {}
            return {"usage": data.get("usage"), "limit": data.get("limit"), "endpoint": url}
        except Exception as e:  # try the older endpoint
            last = e
    raise SystemExit(f"OpenRouter's key endpoint did not answer: {type(last).__name__}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--env", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    now = key_usage(Path(args.env))
    stamp = time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 5.5 * 3600))
    rows = [*READINGS, (stamp, round(float(now["usage"]), 4), "this script, the key endpoint", SINCE_LAST)]
    items = []
    for prev, cur in zip(rows, rows[1:], strict=False):
        items.append(
            {
                "from_ist": prev[0],
                "to_ist": cur[0],
                "usd": round(cur[1] - prev[1], 4),
                "what": cur[3],
                "reading_source": cur[2],
            }
        )
    out = {
        "what": "The entry's OpenRouter use: the key's running total at each logged reading, split by interval",
        "readings": [{"ist": r[0], "key_usage_usd": r[1], "source": r[2]} for r in rows],
        "intervals": items,
        "total_usd": round(float(now["usage"]), 4),
        "key_limit_usd": now["limit"],
        "read_at_ist": stamp,
        "cap_usd": 10,
    }
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"total_usd": out["total_usd"], "read_at_ist": stamp}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
