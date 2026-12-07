"""Pack and unpack the blind field-by-field judging of the real-applications check (eval only, 2026-12-07).

    python scripts/public_judge_pack.py pack --items public-items.jsonl --replies base=<replies> groundex=<replies> \
        --out judge-input.jsonl --key judge-key.json
    python scripts/public_judge_pack.py tally --verdicts verdicts.jsonl --key judge-key.json --out public-docs.json

pack writes, per document, the document text, the field definitions and the two replies as "reply 1" and "reply 2"
in an order fixed by a hash of the document id, so the judge cannot tell which model wrote which; the key goes to a
separate file. tally maps the judge's verdicts back to the models and counts them per verdict.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

VERDICTS = ("correct", "wrong_value", "answered_not_stated", "missed", "quote_not_in_document", "correct_null")


def load(path: str) -> list[dict]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def pack(args: argparse.Namespace) -> None:
    items = load(args.items)
    replies = {}
    for spec in args.replies:
        name, path = spec.split("=", 1)
        replies[name] = {r["id"]: r.get("text") or "" for r in load(path)}
    names = sorted(replies)
    key = {}
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        for it in items:
            flip = int(hashlib.sha256(("judge|" + it["id"]).encode()).hexdigest(), 16) % 2
            order = names[::-1] if flip else names
            key[it["id"]] = {"reply 1": order[0], "reply 2": order[1]}
            fh.write(
                json.dumps(
                    {
                        "doc": it["id"],
                        "kind": it["kind"],
                        "document": it["document"],
                        "fields": it["fields"],
                        "reply 1": replies[order[0]][it["id"]],
                        "reply 2": replies[order[1]][it["id"]],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    Path(args.key).write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(items)} documents packed; key in {args.key}")


def tally(args: argparse.Namespace) -> None:
    key = json.loads(Path(args.key).read_text(encoding="utf-8"))
    counts: dict[str, Counter] = {}
    rows = []
    for v in load(args.verdicts):
        model = key[v["doc"]][v["reply"]]
        counts.setdefault(model, Counter())[v["verdict"]] += 1
        rows.append({**v, "model": model})
    out = {
        "what": "real-applications check: 14 new public specimen documents, 12 fields each, judged field by field by two "
        "sub-agents of the coding agent (7 documents each), blind to which model wrote which reply (eval only; no gold "
        "labels)",
        "first_computed": "2026-12-07",
        "verdict_kinds": VERDICTS,
        "counts": {m: dict(c) for m, c in counts.items()},
        "verdicts": rows,
    }
    Path(args.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out["counts"], indent=1))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack")
    p.add_argument("--items", required=True)
    p.add_argument("--replies", nargs=2, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--key", required=True)
    t = sub.add_parser("tally")
    t.add_argument("--verdicts", required=True)
    t.add_argument("--key", required=True)
    t.add_argument("--out", required=True)
    args = ap.parse_args()
    pack(args) if args.cmd == "pack" else tally(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
