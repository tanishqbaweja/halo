"""Find public specimen documents of kinds the 22-document real set does not have, with Firecrawl's search, for the
"real applications" check (eval only, 2026-12-07; nothing found here is ever trained on).

    python scripts/find_public_documents.py --queries queries.txt --out candidates.jsonl --env-file ../../.env

Each query line is sent to Firecrawl's search (v2; v1 was retired on 2026-12-11) (5 results each, results limited to the query's site: filter) and
every result is written as {"query", "url", "title", "description"}. Choosing, scraping and labelling happen after,
with `python -m groundex.real fetch` for the scrape.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from groundex.client import load_env  # noqa: E402


def search(query: str, key: str, limit: int = 5) -> list[dict]:
    body = json.dumps({"query": query, "limit": limit}).encode()
    req = urllib.request.Request(
        "https://api.firecrawl.dev/v2/search",  # v1 answered 410 Gone from 2026-12-11
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8")).get("data", [])
    return data.get("web", []) if isinstance(data, dict) else data  # v2 groups results by source


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--queries", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--env-file", default="")
    ap.add_argument("--per-minute", type=int, default=8)
    args = ap.parse_args()
    load_env(args.env_file)
    key = os.environ["FIRECRAWL_API_KEY"]
    queries = [q.strip() for q in Path(args.queries).read_text(encoding="utf-8").splitlines() if q.strip()]
    n = 0
    with open(args.out, "a", encoding="utf-8", newline="\n") as fh:
        for q in queries:
            try:
                rows = search(q, key)
            except OSError as e:
                print(f"search failed for {q!r}: {e}", file=sys.stderr)
                rows = []
            for r in rows:
                fh.write(
                    json.dumps(
                        {"query": q, "url": r.get("url"), "title": r.get("title"), "description": r.get("description")}
                    )
                    + "\n"
                )
                n += 1
            time.sleep(60 / args.per_minute)
    print(json.dumps({"queries": len(queries), "results": n}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
