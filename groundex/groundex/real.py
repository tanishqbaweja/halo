"""Real public documents: fetch them with Firecrawl, then turn written labels into eval items.

Fetch (needs FIRECRAWL_API_KEY; the redeemed credits allow 10 scrapes a minute):
    python -m groundex.real fetch --urls urls.txt --out data/real/raw.jsonl --env-file ../../.env

Labels are written in a JSONL file (for this project: drafted by agents, reviewed by the coding agent), one document per line (optionally "crop": {"start", "end"}: the specimen
inside a longer page, from the first marker through the second, each found once):
    {"source_url": ..., "fields": [{"name", "type", "description", "options"?, "value", "evidence", "surface"} ...]}
A present field gives `evidence` (copied from the document) and `surface` (the part of the evidence that states the
value); an absent field gives "value": null. Build checks every evidence is verbatim and every surface sits inside its
evidence, and writes eval items in the generator's format:
    python -m groundex.real build --raw data/real/raw.jsonl --labels data/real/labels.jsonl --out data/real/items.jsonl

A published items file holds some documents only as pointers (licence not confirmed, so the text is not
republished): source URL, crop markers and the SHA-256 of the text. Rebuild them before an eval (needs
FIRECRAWL_API_KEY; every rebuilt text is checked against its hash):
    python -m groundex.real rebuild --items real/items.jsonl --out real/items-full.jsonl --env-file .env
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
from typing import Any

from .client import load_env
from .core import evidence_for


def scrape(url: str, key: str) -> dict[str, Any]:
    # v2 (v1 answered 410 Gone from 2026-12-11; the published real set was scraped with v1), PDFs read up to 10 pages
    body = json.dumps(
        {"url": url, "formats": ["markdown"], "onlyMainContent": True, "parsers": [{"type": "pdf", "maxPages": 10}]}
    ).encode()
    req = urllib.request.Request(
        "https://api.firecrawl.dev/v2/scrape",
        data=body,
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))
    d = data.get("data") or {}
    return {
        "source_url": url,
        "markdown": d.get("markdown", ""),
        "title": (d.get("metadata") or {}).get("title", ""),
        "fetched_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def fetch(urls_path: str, out_path: str, env_file: str, per_minute: int = 9) -> None:
    load_env(env_file)
    key = os.environ.get("FIRECRAWL_API_KEY")
    if not key:
        raise SystemExit("FIRECRAWL_API_KEY is not set")
    done = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as fh:
            done = {json.loads(x)["source_url"] for x in fh if x.strip()}
    with open(urls_path, encoding="utf-8") as fh:
        urls = [u.strip() for u in fh if u.strip() and not u.startswith("#")]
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


def crop_text(doc: str, crop: dict[str, str] | None) -> str | None:
    """The specimen inside a longer page: from the start marker (found once) through the next end marker; None when
    the markers are not found that way. Without crop markers the whole page is the document."""
    if not crop:
        return doc
    start, end = crop["start"], crop["end"]
    i = doc.find(start)
    j = doc.find(end, i + 1 if i >= 0 else 0)
    if i == -1 or j == -1 or doc.count(start) != 1:
        return None
    return doc[i : j + len(end)]


def build(raw_path: str, labels_path: str, out_path: str) -> None:
    with open(raw_path, encoding="utf-8") as fh:
        raw = {json.loads(x)["source_url"]: json.loads(x) for x in fh if x.strip()}
    with open(labels_path, encoding="utf-8") as fh:
        label_lines = [x for x in fh if x.strip()]
    items, problems = [], []
    for n, line in enumerate(label_lines):
        lab = json.loads(line)
        doc = crop_text(lab.get("document") or raw[lab["source_url"]]["markdown"], lab.get("crop"))
        if doc is None:
            problems.append(f"{lab['source_url']}: crop markers not found once in order")
            continue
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
            gold[f["name"]] = {
                "value": f["value"],
                "surface": f["surface"],
                "anchors": [span],
                "evidence": evidence_for(doc, span),
            }
            # other places the document states the same field (a name repeated in page headers, net pay in the header
            # and on the deposit line), chosen when labelling: positions in the (cropped) document where the surface starts
            alts = []
            for p in f.get("alt_positions", []):
                if doc[p : p + len(f["surface"])] != f["surface"]:
                    problems.append(f"{lab['source_url']} / {f['name']}: alt position {p} does not hold the surface")
                    continue
                if [p, p + len(f["surface"])] != span:
                    alts.append([p, p + len(f["surface"])])
            for s, e in f.get(
                "alt_spans", []
            ):  # a restatement written differently ("JENNIFER WASHINGTON", "1,392.71")
                if not (0 <= s < e <= len(doc)):
                    problems.append(f"{lab['source_url']} / {f['name']}: alt span {s}-{e} outside the document")
                    continue
                alts.append([s, e])
            if alts:
                gold[f["name"]]["alt_anchors"] = alts
        items.append(
            {
                "id": f"real-{n:04d}",
                "split": "eval",
                "seed": None,
                "index": n,
                "generator": "real",
                "family": lab.get("family", "real"),
                "skin": "real",
                "noise": {},
                "source_url": lab["source_url"],
                "fields": fields,
                "document": doc,
                "gold": gold,
            }
        )
    if problems:
        raise SystemExit("label problems:\n" + "\n".join(problems))
    with open(out_path, "w", encoding="utf-8") as fh:
        for it in items:
            fh.write(json.dumps(it, ensure_ascii=False) + "\n")
    print(f"{len(items)} real items -> {out_path}")


def rebuild(items_path: str, out_path: str, env_file: str) -> None:
    """Fill in the text of pointer rows: items published without their document (`document` null) because its
    licence could not be confirmed. Each is scraped again from `source_url`, cropped with `pointer.crop` exactly as
    `build` did, and must match `pointer.sha256`; every other row is copied as it is. A row marked
    `pointer.rebuildable: false` (its source no longer scrapes to the same text) is left out of the output."""
    with open(items_path, encoding="utf-8") as fh:
        items = [json.loads(x) for x in fh if x.strip()]
    skipped = [it["id"] for it in items if it.get("document") is None and not it["pointer"].get("rebuildable", True)]
    items = [it for it in items if it["id"] not in skipped]
    if skipped:
        print(f"left out (no exact rebuild possible): {', '.join(skipped)}", file=sys.stderr)
    key = None
    for it in items:
        if it.get("document") is not None:
            continue
        if key is None:
            load_env(env_file)
            key = os.environ.get("FIRECRAWL_API_KEY")
            if not key:
                raise SystemExit("FIRECRAWL_API_KEY is not set: it is needed to rebuild the pointer rows")
        ptr = it["pointer"]
        doc = crop_text(scrape(it["source_url"], key)["markdown"], ptr.get("crop"))
        if doc is None or hashlib.sha256(doc.encode("utf-8")).hexdigest() != ptr["sha256"]:
            raise SystemExit(f"{it['id']}: the rebuilt text does not match the published SHA-256 (the source changed)")
        it["document"] = doc
        print(f"[ok] {it['id']}: rebuilt and verified ({len(doc)} chars)", file=sys.stderr)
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
    r = sub.add_parser("rebuild", help="fill in the pointer rows of a published items file (needs FIRECRAWL_API_KEY)")
    r.add_argument("--items", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--env-file", default="")
    args = ap.parse_args(argv)
    if args.cmd == "fetch":
        fetch(args.urls, args.out, args.env_file)
    elif args.cmd == "build":
        build(args.raw, args.labels, args.out)
    else:
        rebuild(args.items, args.out, args.env_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
