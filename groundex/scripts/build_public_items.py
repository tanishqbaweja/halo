"""Turn the real-applications documents into eval items (eval only, 2026-12-07; nothing here is trained on).

    python scripts/build_public_items.py --raw raw.jsonl --fields fields.json --out public-items.jsonl

raw.jsonl: the Firecrawl scrapes ({"source_url", "markdown"}, from `groundex.real fetch`). fields.json: per document
{"doc", "source_url", "kind", "usable", "crop_start", "crop_end", "fields": [{"name", "type", "description",
"options"?, "stated"}]}. Each usable document becomes one item: the cropped text (from crop_start through crop_end,
each found exactly once), its fields, and no gold answers (every gold entry null). The replies are judged field by field
afterwards, so the scores run_eval prints for these items mean nothing and are not reported.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--raw", required=True)
    ap.add_argument("--fields", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    raw = {}
    for line in Path(args.raw).read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            raw[r["source_url"]] = r["markdown"]
    docs = json.loads(Path(args.fields).read_text(encoding="utf-8"))
    out, skipped = [], []
    for d in docs:
        md = raw.get(d["source_url"], "")
        if not d.get("usable") or not md:
            skipped.append((d["doc"], d.get("why_not") or "no scrape"))
            continue
        a, b = d["crop_start"], d["crop_end"]
        if md.count(a) != 1 or md.count(b) != 1 or md.index(a) > md.index(b):
            skipped.append((d["doc"], "crop markers not found exactly once, in order"))
            continue
        text = md[md.index(a) : md.index(b) + len(b)]
        fields = []
        for f in d["fields"]:
            spec = {"name": f["name"], "type": f["type"], "description": f["description"]}
            if f["type"] == "enum":
                spec["options"] = f.get("options") or []
            fields.append(spec)
        names = [f["name"] for f in fields]
        if len(set(names)) != len(names):
            skipped.append((d["doc"], "duplicate field names"))
            continue
        out.append(
            {
                "id": d["doc"],
                "split": "eval",
                "family": "public-" + d["kind"].replace(" ", "_")[:40],
                "kind": d["kind"],
                "source_url": d["source_url"],
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "document": text,
                "fields": fields,
                "stated": {f["name"]: f["stated"] for f in d["fields"]},
                "gold": {n: None for n in names},
            }
        )
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        for it in out:
            fh.write(json.dumps(it, ensure_ascii=False) + "\n")
    print(
        json.dumps({"items": len(out), "fields": sum(len(it["fields"]) for it in out), "skipped": skipped}, indent=1)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
