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
import contextlib
import json
import os
import random
import re
import sys
from typing import Any

from .client import ChatClient, load_env
from .core import evidence_for
from .text import find_token

STYLES = [
    "a formal letter with a letterhead",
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


_LIST_MARKER = re.compile(
    r"^([\s*#>-]*)(?:\d{1,2}(?:\.\d{1,2})*[.)](?=\s)|\d{1,2}\.\d{1,2}(?=\s+[A-Z]))", re.MULTILINE
)
_ODD_SPACE = re.compile("[\u00a0\u2002-\u200b\u202f\u205f\u3000]")
_DASHES = re.compile("[\u2010-\u2015\u2212]")


def normalise(text: str) -> str:
    """Typography a model adds that changes no value: odd spaces, markdown line breaks, fences around the reply."""
    text = _DASHES.sub("-", _ODD_SPACE.sub(" ", text)).replace("\r\n", "\n")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    text = text.strip().strip("`").strip()
    if text.startswith('"""'):
        text = text.strip('"').strip()
    return text


def _numbers(text: str) -> set[str]:
    """Digit runs (with their separators) as they appear; used to detect invented numbers, dates and amounts.
    Numbered-list markers at the start of a line ("3. ") are not facts and do not count."""
    text = _LIST_MARKER.sub(r"\1", text)
    return {m.group(0).strip(".,:-/") for m in _FACTLIKE.finditer(text)}


def _values(token: str) -> set[float]:
    """The numbers a token can mean: "1,234.50" and "1.234,50" both mean 1234.5; "80.00" means 80."""
    out = set()
    parts = [token] + [q for q in re.split(r"[-/:]", token) if q]  # a range or a date gives its parts too
    for cand in [c for q in parts for c in (q.replace(",", ""), q.replace(".", "").replace(",", "."), q)]:
        with contextlib.suppress(ValueError):
            out.add(round(float(cand), 6))
    return out


def invented(original: str, rewrite: str) -> list[str]:
    """Numbers in the rewrite that the original never states, as text or as a value (a reformatted number is fine)."""
    orig_tokens = _numbers(original)
    orig_values = set().union(*(_values(t) for t in orig_tokens)) if orig_tokens else set()
    return sorted(t for t in _numbers(rewrite) - orig_tokens if not (_values(t) & orig_values))


def drop_ambiguous(item: dict[str, Any]) -> dict[str, Any]:
    """The item without the requested fields whose text another stated field shares or contains (their anchors would
    be ambiguous after a rewrite); the rest of the request is kept."""
    present = {n: g for n, g in item["gold"].items() if g is not None}
    bad = {
        n
        for n, g in present.items()
        for m, h in present.items()
        if m != n and (g["surface"] == h["surface"] or g["surface"] in h["surface"] or h["surface"] in g["surface"])
    }
    if not bad:
        return item
    return {
        **item,
        "fields": [f for f in item["fields"] if f["name"] not in bad],
        "gold": {n: g for n, g in item["gold"].items() if n not in bad},
    }


def rewrite_prompt(item: dict[str, Any], style: str, surfaces: list[str]) -> list[dict[str, str]]:
    keep = "\n".join(f"- {s}" for s in surfaces)
    user = (
        f"Rewrite the document below as {style}.\n\nRules:\n"
        "1. Each of these values must appear in your text exactly as written here, character for character "
        "(same digits, punctuation, spelling and capitalisation):\n"
        f"{keep}\n"
        "2. Do not add any name, date, amount, number, identifier, address or contact detail that is not in the "
        "original document: no new letter date, reference number or page numbers either. You may leave out "
        "details that are not in the list above.\n"
        "3. Change the layout, the labels and the wording freely, and keep it realistic.\n"
        "4. Reply with the rewritten document only.\n\n"
        f'Original document:\n"""\n{item["document"]}\n"""'
    )
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def check(item: dict[str, Any], text: str) -> tuple[dict[str, Any] | None, str]:
    """(the rewritten item with fresh anchors and evidence, "ok"), or (None, why it was rejected)."""
    text = normalise(text)
    present = {n: g for n, g in item["gold"].items() if g is not None}
    surfaces = {g["surface"] for g in present.values()}
    if len(surfaces) != len(present):  # two fields stated with the same text: their anchors would be ambiguous
        return None, "two fields share a surface"
    for name, g in present.items():  # a value of one field must not sit inside another field's text
        for other, h in present.items():
            if other != name and g["surface"] in h["surface"]:
                return None, "a surface sits inside another"
    new_numbers = invented(item["document"], text)
    if new_numbers:
        return None, f"invented numbers {new_numbers[:5]}"
    gold: dict[str, Any] = {}
    for name, g in item["gold"].items():
        if g is None:
            gold[name] = None
            continue
        surface = g["surface"]
        variants = [surface]
        if "\n" in surface:  # a multi-line address may come back on one line
            parts = [x.strip() for x in surface.split("\n")]
            variants += [", ".join(parts), " ".join(parts)]
        spans: list[list[int]] = []
        for variant in variants:
            i = find_token(text, variant)
            while i != -1:
                spans.append([i, i + len(variant)])
                i = find_token(text, variant, i + 1)
            if spans:
                surface = variant
                break
        if not spans:
            return None, f"lost value of {name} ({g['surface'][:30]!r})"
        gold[name] = {
            **{k: v for k, v in g.items() if k != "alt_anchors"},
            "surface": surface,
            "anchors": spans,
            "evidence": evidence_for(text, spans[0]),
        }
    return {**item, "id": item["id"] + "-rw", "document": text, "gold": gold}, "ok"


def accept(item: dict[str, Any], text: str) -> dict[str, Any] | None:
    """The rewritten item, or None if a value is lost, a number is invented or anchors would be ambiguous."""
    return check(item, text)[0]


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
    load_env(args.env_file)
    client = ChatClient(args.base_url, os.environ.get(args.api_key_env))
    with open(args.items, encoding="utf-8") as fh:
        items = [json.loads(x) for x in fh if x.strip()]
    if any(it["split"] != "train" for it in items):
        raise SystemExit("rewrites are for training items only")
    items = items[: args.limit] if args.limit else items

    raw_path = args.out + ".raw.jsonl"  # every reply, kept or not, with the reason: paid for once, inspectable
    seen = set()
    if os.path.exists(raw_path):
        with open(raw_path, encoding="utf-8") as fh:
            seen = {json.loads(x)["id"] for x in fh if x.strip()}
    # items whose anchors would be ambiguous fail whatever the model writes: skip them before paying for a call
    items = [drop_ambiguous(it) for it in items]  # keep the item, drop only fields whose anchors would be ambiguous
    todo = [
        it
        for it in items
        if it["id"] not in seen
        and check(it, it["document"])[0] is not None
        and sum(g is not None for g in it["gold"].values()) >= 4
    ]
    skipped = len(items) - len(seen) - len(todo)

    def one(it: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any]]:
        rng = random.Random(f"rewrite|{it['id']}")
        style = rng.choice(STYLES)
        surfaces = sorted({g["surface"] for g in it["gold"].values() if g is not None})
        res = client.complete(
            rewrite_prompt(it, style, surfaces), args.model, temperature=args.temperature, max_tokens=3000
        )
        out, reason = check(it, res["text"]) if res["finish_reason"] == "stop" else (None, "truncated")
        if out is not None:
            out["rewrite"] = {"model": args.model, "style": style, "source_id": it["id"]}
        raw = {
            "id": it["id"],
            "model": args.model,
            "style": style,
            "reason": reason,
            "text": res["text"],
            "usage": res.get("usage", {}),
        }
        return out, raw

    kept = rejected = tokens_in = tokens_out = 0
    reasons: dict[str, int] = {}
    with (
        open(args.out, "a", encoding="utf-8") as fh,
        open(raw_path, "a", encoding="utf-8") as rfh,
        cf.ThreadPoolExecutor(args.workers) as pool,
    ):
        for out, raw in pool.map(one, todo):
            tokens_in += raw["usage"].get("prompt_tokens", 0)
            tokens_out += raw["usage"].get("completion_tokens", 0)
            rfh.write(json.dumps(raw, ensure_ascii=False) + "\n")
            key = raw["reason"].split(" [")[0].split(" (")[0]
            reasons[key] = reasons.get(key, 0) + 1
            if out is None:
                rejected += 1
                continue
            kept += 1
            fh.write(json.dumps(out, ensure_ascii=False) + "\n")
    print(
        json.dumps(
            {
                "kept": kept,
                "rejected": rejected,
                "reasons": reasons,
                "already_done": len(seen),
                "skipped_ambiguous": skipped,
                "prompt_tokens": tokens_in,
                "completion_tokens": tokens_out,
            }
        ),
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
