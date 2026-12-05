"""Real public documents: fetch them with Firecrawl, then turn hand-written labels into eval items.

Fetch (needs FIRECRAWL_API_KEY; the redeemed credits allow 10 scrapes a minute):
    python -m groundex.real fetch --urls urls.txt --out data/real/raw.jsonl --env-file ../../.env

Labels are written by hand in a JSONL file, one document per line (optionally "crop": {"start", "end"}: the specimen
inside a longer page, from the first marker through the second, each found once):
    {"source_url": ..., "fields": [{"name", "type", "description", "options"?, "value", "evidence", "surface"} ...]}
A present field gives `evidence` (copied from the document) and `surface` (the part of the evidence that states the
value); an absent field gives "value": null. Build checks every evidence is verbatim and every surface sits inside its
evidence, and writes eval items in the generator's format:
    python -m groundex.real build --raw data/real/raw.jsonl --labels data/real/labels.jsonl --out data/real/items.jsonl
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from typing import Any

from .client import load_env
from .core import evidence_for


def scrape(url: str, key: str) -> dict[str, Any]:
    body = json.dumps({"url": url, "formats": ["markdown"], "onlyMainContent": True}).encode()
    req = urllib.request.Request("https://api.firecrawl.dev/v1/scrape", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))
    d = data.get("data") or {}
    return {"source_url": url, "markdown": d.get("markdown", ""), "title": (d.get("metadata") or {}).get("title", ""),
            "fetched_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def fetch(urls_path: str, out_path: str, env_file: str, per_minute: int = 9) -> None:
    load_env(env_file)
    key = os.environ.get("FIRECRAWL_API_KEY")
    if not key:
        raise SystemExit("FIRECRAWL_API_KEY is not set")
    done = set()
    if os.path.exists(out_path):
        done = {json.loads(x)["source_url"] for x in open(out_path, encoding="utf-8") if x.strip()}
    urls = [u.strip() for u in open(urls_path, encoding="utf-8") if u.strip() and not u.startswith("#")]
    with open(out_path, "a", encoding="utf-8") as fh:
        for url in urls:
            if url in done:
                continue
            try:
                rec = scrape(url, key)
            except OSError as e:
                print(f"[skip] {url}: {e}", file=sys.stderr)
                continue
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            print(f"[ok] {url} ({len(rec['markdown'])} chars)", file=sys.stderr)
            time.sleep(60 / per_minute)


def build(raw_path: str, labels_path: str, out_path: str) -> None:
    raw = {json.loads(x)["source_url"]: json.loads(x) for x in open(raw_path, encoding="utf-8") if x.strip()}
    items, problems = [], []
    for n, line in enumerate(x for x in open(labels_path, encoding="utf-8") if x.strip()):
        lab = json.loads(line)
        doc = lab.get("document") or raw[lab["source_url"]]["markdown"]
        if lab.get("crop"):  # the specimen inside a longer page: from the start marker through the end marker
            start, end = lab["crop"]["start"], lab["crop"]["end"]
            i = doc.find(start)
            j = doc.find(end, i + 1 if i >= 0 else 0)
            if i == -1 or j == -1 or doc.count(start) != 1:
                problems.append(f"{lab['source_url']}: crop markers not found once in order")
                continue
            doc = doc[i:j + len(end)]
        fields, gold = [], {}
        for f in lab["fields"]:
            spec = {k: f[k] for k in ("name", "type", "description") if k in f}
            if f.get("options"):
                spec["options"] = f["options"]
            spec["key"] = f["name"]
            fields.append(spec)
            if f.get("value") is None:
                gold[f["name"]] = None
                continue
            ev_at = doc.find(f["evidence"])
            sf_at = f["evidence"].find(f["surface"])
            if ev_at == -1 or sf_at == -1:
                problems.append(f"{lab['source_url']} / {f['name']}: evidence not verbatim or surface not in evidence")
                continue
            if doc.count(f["evidence"]) > 1:
                problems.append(f"{lab['source_url']} / {f['name']}: evidence occurs more than once; quote more")
                continue
            span = [ev_at + sf_at, ev_at + sf_at + len(f["surface"])]
            gold[f["name"]] = {"value": f["value"], "surface": f["surface"], "anchors": [span],
                               "evidence": evidence_for(doc, span)}
            # other places the document states the same field (a name repeated in page headers, net pay in the header
            # and on the deposit line), chosen by hand: positions in the (cropped) document where the surface starts
            alts = []
            for p in f.get("alt_positions", []):
                if doc[p:p + len(f["surface"])] != f["surface"]:
                    problems.append(f"{lab['source_url']} / {f['name']}: alt position {p} does not hold the surface")
                    continue
                if [p, p + len(f["surface"])] != span:
                    alts.append([p, p + len(f["surface"])])
            for s, e in f.get("alt_spans", []):  # a restatement written differently ("JENNIFER WASHINGTON", "1,392.71")
                if not (0 <= s < e <= len(doc)):
                    problems.append(f"{lab['source_url']} / {f['name']}: alt span {s}-{e} outside the document")
                    continue
                alts.append([s, e])
            if alts:
                gold[f["name"]]["alt_anchors"] = alts
        items.append({"id": f"real-{n:04d}", "split": "eval", "seed": None, "index": n, "generator": "real",
                      "family": lab.get("family", "real"), "skin": "real", "noise": {}, "source_url": lab["source_url"],
                      "fields": fields, "document": doc, "gold": gold})
    if problems:
        raise SystemExit("label problems:\n" + "\n".join(problems))
    with open(out_path, "w", encoding="utf-8") as fh:
        for it in items:
            fh.write(json.dumps(it, ensure_ascii=False) + "\n")
    print(f"{len(items)} real items -> {out_path}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--urls", required=True)
    f.add_argument("--out", required=True)
    f.add_argument("--env-file", default="")
    b = sub.add_parser("build")
    b.add_argument("--raw", required=True)
    b.add_argument("--labels", required=True)
    b.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "fetch":
        fetch(args.urls, args.out, args.env_file)
    else:
        build(args.raw, args.labels, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
