"""The renamed-field test (eval only, 2026-12-07): the same eval documents, with every requested field's name and
description reworded by a model of another family, to test whether the fine-tune learned extraction or the training
field vocabulary (the eval items of the training families reuse it word for word).

    python -m groundex.rename_fields paraphrase --items eval-s4.jsonl real-items.jsonl --out renames.jsonl \
        --base-url https://api.tokenfactory.nebius.com/v1 --api-key-env NEBIUS_API_KEY --env-file ../.env
    python -m groundex.rename_fields build --items eval-s4.jsonl --renames renames.jsonl [--verdicts verdicts.jsonl] \
        --out eval-s4-renamed.jsonl

paraphrase asks the model for a new snake_case name and a reworded description for each distinct field (name, type,
description, options), 20 fields per request; the type and the enum options never change. build rewrites the items:
documents, gold values and anchors are unchanged, only field names (and the gold keys) and descriptions change. A
paraphrase is used only if it passes the checks in `usable` and, when a verdicts file is given (one JSON object per
field: {"key", "accept", "reason"}), was accepted there; otherwise the field keeps its original wording, and build
reports how many fields were renamed. Nothing here is ever used for training.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
from pathlib import Path
from typing import Any

from .client import ChatClient, load_env

MODEL = "openai/gpt-oss-120b"
_NAME = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$")
INSTRUCTIONS = """You reword the field definitions of a document-extraction task, so that a model can be tested on \
field names and descriptions it has never seen. For each field below, give:
- "new_name": a new snake_case name built from different words (synonyms, another phrasing). It must not equal the old \
name, must not be the old words reordered, and should keep the old name's main noun only if no natural synonym exists.
- "new_description": the description reworded in your own words with exactly the same meaning: the same thing, the \
same party or scope, the same exclusions ("not the ...") and the same format hints. Add nothing and drop nothing.
Do not change the type or the options. Reply with one JSON object {"fields": [{"key": ..., "new_name": ..., \
"new_description": ...}, ...]} covering every key given, and nothing else.

Fields:
"""


def spec_key(f: dict[str, Any]) -> str:
    return json.dumps([f["name"], f["type"], f["description"], list(f.get("options") or [])], ensure_ascii=False)


def load_rows(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def distinct_fields(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    for it in items:
        for f in it["fields"]:
            seen.setdefault(spec_key(f), f)
    return [seen[k] for k in sorted(seen)]


def usable(f: dict[str, Any], r: dict[str, Any] | None) -> bool:
    """Mechanical checks: a valid, different snake_case name and a non-empty, different description."""
    if not r:
        return False
    name, desc = r.get("new_name"), r.get("new_description")
    if not isinstance(name, str) or not _NAME.match(name) or name == f["name"]:
        return False
    if sorted(name.split("_")) == sorted(f["name"].split("_")):
        return False
    return isinstance(desc, str) and bool(desc.strip()) and desc.strip() != f["description"].strip()


def paraphrase(args: argparse.Namespace) -> int:
    load_env(args.env_file)
    client = ChatClient(args.base_url, os.environ.get(args.api_key_env))
    fields = distinct_fields([it for p in args.items for it in load_rows(p)])
    done: dict[str, dict[str, Any]] = {}
    if Path(args.out).exists():
        done = {r["key"]: r for r in load_rows(args.out)}
    todo = [f for f in fields if spec_key(f) not in done]
    batches = [todo[i : i + 20] for i in range(0, len(todo), 20)]

    def one(batch: list[dict[str, Any]]) -> list[dict[str, Any]]:
        lines = "\n".join(
            json.dumps(
                {
                    "key": spec_key(f),
                    "name": f["name"],
                    "type": f["type"],
                    "description": f["description"],
                    **({"options": f["options"]} if f.get("options") else {}),
                },
                ensure_ascii=False,
            )
            for f in batch
        )
        res = client.complete(
            [{"role": "user", "content": INSTRUCTIONS + lines}], args.model, temperature=0.3, max_tokens=8000
        )
        text = res["text"].strip()
        start, end = text.find("{"), text.rfind("}")
        try:
            got = {r["key"]: r for r in json.loads(text[start : end + 1])["fields"]}
        except (ValueError, KeyError, TypeError):
            got = {}
        return [
            {
                "key": spec_key(f),
                "old_name": f["name"],
                "old_description": f["description"],
                "model": args.model,
                **{k: got.get(spec_key(f), {}).get(k) for k in ("new_name", "new_description")},
            }
            for f in batch
        ]

    with open(args.out, "a", encoding="utf-8") as fh, cf.ThreadPoolExecutor(args.workers) as pool:
        for rows in pool.map(one, batches):
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    rows = load_rows(args.out)
    ok = sum(usable({"name": r["old_name"], "description": r["old_description"]}, r) for r in rows)
    print(json.dumps({"fields": len(fields), "rows": len(rows), "mechanically_usable": ok}))
    return 0


def build(args: argparse.Namespace) -> int:
    renames = {r["key"]: r for r in load_rows(args.renames)}
    verdicts = {v["key"]: v for v in load_rows(args.verdicts)} if args.verdicts else None
    items = load_rows(args.items)
    out, renamed, kept = [], 0, 0
    for it in items:
        new_fields, new_gold, used = [], {}, set()
        for f in it["fields"]:
            r = renames.get(spec_key(f))
            ok = usable(f, r) and (verdicts is None or bool(verdicts.get(spec_key(f), {}).get("accept")))
            name = r["new_name"] if ok else f["name"]
            if name in used or (ok and name in {g["name"] for g in it["fields"]}):
                name, ok = f["name"], False  # a clash within the item: keep the original wording
            used.add(name)
            renamed += ok
            kept += not ok
            new_fields.append({**f, "name": name, "description": r["new_description"] if ok else f["description"]})
            new_gold[name] = it["gold"][f["name"]]
        out.append({**it, "id": it["id"] + "-rn", "fields": new_fields, "gold": new_gold, "renamed_fields": True})
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        for it in out:
            fh.write(json.dumps(it, ensure_ascii=False) + "\n")
    print(json.dumps({"items": len(out), "fields_renamed": renamed, "fields_kept": kept}))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("paraphrase")
    p.add_argument("--items", nargs="+", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--base-url", required=True)
    p.add_argument("--api-key-env", default="NEBIUS_API_KEY")
    p.add_argument("--env-file", default="")
    p.add_argument("--model", default=MODEL)
    p.add_argument("--workers", type=int, default=6)
    b = sub.add_parser("build")
    b.add_argument("--items", required=True)
    b.add_argument("--renames", required=True)
    b.add_argument("--verdicts", default="")
    b.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    return paraphrase(args) if args.cmd == "paraphrase" else build(args)


if __name__ == "__main__":
    raise SystemExit(main())
