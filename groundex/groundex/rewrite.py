"""LLM rewrites of generated documents, for more varied training layouts (train split only).

A large open model rewrites a generated document in another style. The rewrite is kept only if every stated value
survives character for character and it adds no number, date or amount the original did not have, so the gold record
stays exact. The gold anchors are then every occurrence of each value in the rewrite.

    python -m groundex.rewrite --items train.jsonl --out rewritten.jsonl --base-url <OpenAI-compatible URL>
        --api-key-env NEBIUS_API_KEY --model <model> [--limit 20]
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import random
import re
import sys
from typing import Any

from .client import ChatClient, load_env
from .core import evidence_for
from .text import find_token

STYLES = [
    "a formal letter with a letterhead and a reference line",
    "an email, with a short greeting and the details woven into sentences and a short list",
    "a plain-text export from a business system, one field per line with terse labels",
    "a scanned form with numbered section headings",
    "a message a colleague forwards in a chat, informal, with the key details",
    "a summary note written by an assistant for a manager, in short paragraphs",
    "a markdown document with headings and a table",
    "a notice with a title, a short body and a details block at the end",
]

SYSTEM = "You rewrite documents faithfully. You keep facts exactly as written and you never invent new facts."

_FACTLIKE = re.compile(r"\d[\d.,/:\-]*\d|\d")


def _numbers(text: str) -> set[str]:
    """Digit runs (with their separators) as they appear; used to detect invented numbers, dates and amounts."""
    return {m.group(0).strip(".,:-/") for m in _FACTLIKE.finditer(text)}


def rewrite_prompt(item: dict[str, Any], style: str, surfaces: list[str]) -> list[dict[str, str]]:
    keep = "\n".join(f"- {s}" for s in surfaces)
    user = (
        f"Rewrite the document below as {style}.\n\nRules:\n"
        "1. Each of these values must appear in your text exactly as written here, character for character "
        "(same digits, punctuation, spelling and capitalisation):\n"
        f"{keep}\n"
        "2. Do not add any name, date, amount, number, identifier, address or contact detail that is not in the "
        "original document. You may leave out details that are not in the list above.\n"
        "3. Change the layout, the labels and the wording freely, and keep it realistic.\n"
        "4. Reply with the rewritten document only.\n\n"
        f'Original document:\n"""\n{item["document"]}\n"""'
    )
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def accept(item: dict[str, Any], text: str) -> dict[str, Any] | None:
    """The rewritten item with fresh anchors and evidence, or None if a value is lost or a number is invented."""
    text = text.strip().strip("`").strip()
    if text.startswith('"""'):
        text = text.strip('"').strip()
    present = {n: g for n, g in item["gold"].items() if g is not None}
    surfaces = {g["surface"] for g in present.values()}
    if len(surfaces) != len(present):  # two fields stated with the same text: their anchors would be ambiguous
        return None
    if not _numbers(text) <= _numbers(item["document"]):
        return None
    gold: dict[str, Any] = {}
    for name, g in item["gold"].items():
        if g is None:
            gold[name] = None
            continue
        spans, i = [], find_token(text, g["surface"])
        while i != -1:
            spans.append([i, i + len(g["surface"])])
            i = find_token(text, g["surface"], i + 1)
        if not spans:
            return None
        gold[name] = {**{k: v for k, v in g.items() if k != "alt_anchors"}, "anchors": spans,
                      "evidence": evidence_for(text, spans[0])}
    for name, g in item["gold"].items():  # a value of one field must not sit inside another field's text
        if g is None:
            continue
        for other, h in present.items():
            if other != name and g["surface"] in h["surface"]:
                return None
    return {**item, "id": item["id"] + "-rw", "document": text, "gold": gold}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--api-key-env", required=True)
    ap.add_argument("--env-file", default="")
    ap.add_argument("--model", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--temperature", type=float, default=0.8)
    args = ap.parse_args(argv)
    import os
    load_env(args.env_file)
    client = ChatClient(args.base_url, os.environ.get(args.api_key_env))
    with open(args.items, encoding="utf-8") as fh:
        items = [json.loads(x) for x in fh if x.strip()]
    if any(it["split"] != "train" for it in items):
        raise SystemExit("rewrites are for training items only")
    items = items[: args.limit] if args.limit else items

    def one(it: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any]]:
        rng = random.Random(f"rewrite|{it['id']}")
        style = rng.choice(STYLES)
        surfaces = sorted({g["surface"] for g in it["gold"].values() if g is not None})
        res = client.complete(rewrite_prompt(it, style, surfaces), args.model, temperature=args.temperature,
                              max_tokens=3000)
        out = accept(it, res["text"]) if res["finish_reason"] == "stop" else None
        if out is not None:
            out["rewrite"] = {"model": args.model, "style": style, "source_id": it["id"]}
        return it, out, res.get("usage", {})

    kept = rejected = tokens_in = tokens_out = 0
    with open(args.out, "a", encoding="utf-8") as fh, cf.ThreadPoolExecutor(args.workers) as pool:
        for it, out, usage in pool.map(one, items):
            tokens_in += usage.get("prompt_tokens", 0)
            tokens_out += usage.get("completion_tokens", 0)
            if out is None:
                rejected += 1
                continue
            kept += 1
            fh.write(json.dumps(out, ensure_ascii=False) + "\n")
    print(json.dumps({"kept": kept, "rejected": rejected, "prompt_tokens": tokens_in,
                      "completion_tokens": tokens_out}), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
