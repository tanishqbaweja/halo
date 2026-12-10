"""A blind second labelling of the real documents by another model family (results/EXPERIMENTS.md, 20261210-label-audit).

    python scripts/label_audit.py --items <items-v2.jsonl> --out-dir <run dir> --json results/label_audit.json \
        [--model google/gemini-3.1-pro-preview] [--env-file <.env>]

Each document goes to the labeller once, with the same prompt groundex gets (groundex.prompt.messages) and never the
labels; a reply that does not parse is retried once. Agreement per field: both null, or both non-null and
groundex.score.value_matches accepts the labeller's value against the gold value. The OpenRouter key comes from
OPENROUTER_API_KEY or the --env-file; it is never printed or written.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.prompt import messages  # noqa: E402
from groundex.score import parse_reply, read_prediction, value_matches  # noqa: E402

URL = "https://openrouter.ai/api/v1/chat/completions"


def load_key(env_file: str | None) -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key and env_file:
        for line in Path(env_file).read_text(encoding="utf-8").splitlines():
            if line.startswith("OPENROUTER_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not key:
        sys.exit("no OpenRouter key")
    return key


def call(key: str, model: str, msgs: list[dict[str, str]], max_tokens: int) -> dict[str, Any]:
    body = json.dumps(
        {"model": model, "messages": msgs, "temperature": 0, "max_tokens": max_tokens, "usage": {"include": True}}
    )
    req = urllib.request.Request(
        URL,
        data=body.encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "X-Title": "groundex label audit",
        },
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read().decode("utf-8"))


def kappa(table: dict[tuple[bool, bool], int]) -> float | None:
    n = sum(table.values())
    if not n:
        return None
    po = (table[(True, True)] + table[(False, False)]) / n
    g_yes = (table[(True, True)] + table[(True, False)]) / n
    l_yes = (table[(True, True)] + table[(False, True)]) / n
    pe = g_yes * l_yes + (1 - g_yes) * (1 - l_yes)
    return None if pe == 1 else round((po - pe) / (1 - pe), 4)


def compare(item: dict[str, Any], reply: str) -> list[dict[str, Any]]:
    obj = parse_reply(reply)
    rows = []
    for f in item["fields"]:
        gold = item["gold"][f["name"]]
        value, evidence = read_prediction(obj, f["name"])
        g_stated, l_stated = gold is not None, value is not None
        agree = value_matches(f["type"], value, gold["value"]) if g_stated and l_stated else g_stated == l_stated
        rows.append(
            {
                "id": item["id"],
                "field": f["name"],
                "gold_stated": g_stated,
                "labeller_stated": l_stated,
                "agree": bool(agree),
                "gold_value": gold["value"] if gold else None,
                "labeller_value": value,
                "labeller_quote": (evidence or "")[:200] if isinstance(evidence, str) else None,
            }
        )
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--model", default="google/gemini-3.1-pro-preview")
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--env-file")
    args = ap.parse_args(argv)
    key = load_key(args.env_file)
    items = [json.loads(x) for x in Path(args.items).read_text(encoding="utf-8").splitlines() if x.strip()]
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    replies_path = out / "replies.jsonl"
    done = {}
    if replies_path.exists():
        done = {
            r["id"]: r for r in map(json.loads, replies_path.read_text(encoding="utf-8").splitlines()) if r.get("text")
        }
    cost = 0.0
    with open(replies_path, "a", encoding="utf-8", newline="\n") as fh:
        for it in items:
            if it["id"] in done:
                continue
            msgs = messages(it)
            text, usage, tries = "", {}, 0
            for attempt in (1, 2):
                tries = attempt
                resp = call(key, args.model, msgs, args.max_tokens)
                text = (resp.get("choices") or [{}])[0].get("message", {}).get("content") or ""
                usage = resp.get("usage") or {}
                cost += float(usage.get("cost") or 0)
                if parse_reply(text) is not None:
                    break
                time.sleep(2)
            row = {"id": it["id"], "model": args.model, "text": text, "tries": tries, "usage": usage}
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            done[it["id"]] = row
            print(json.dumps({"id": it["id"], "parsed": parse_reply(text) is not None, "tries": tries}))
    rows = [r for it in items for r in compare(it, done[it["id"]]["text"])]
    table = {(g, ll): 0 for g in (True, False) for ll in (True, False)}
    for r in rows:
        table[(r["gold_stated"], r["labeller_stated"])] += 1
    both = [r for r in rows if r["gold_stated"] and r["labeller_stated"]]
    result = {
        "what": "a blind second labelling of the 22 real documents by another model family, compared with the published "
        "labels (drafted and reviewed by Claude agents); no label was changed",
        "registration": "results/EXPERIMENTS.md, 20261210-label-audit (registered 2026-12-10 09:11 IST in commit 154eff99, "
        "before any call)",
        "labeller": args.model,
        "documents": len(items),
        "fields": len(rows),
        "agree": sum(r["agree"] for r in rows),
        "agreement_rate": round(sum(r["agree"] for r in rows) / len(rows), 4) if rows else None,
        "stated_table": {
            "gold stated, labeller stated": table[(True, True)],
            "gold stated, labeller null": table[(True, False)],
            "gold null, labeller stated": table[(False, True)],
            "gold null, labeller null": table[(False, False)],
        },
        "stated_kappa": kappa(table),
        "value_agreement_when_both_stated": round(sum(r["agree"] for r in both) / len(both), 4) if both else None,
        "replies_unparsed": sum(parse_reply(done[it["id"]]["text"]) is None for it in items),
        "cost_usd_this_run": round(cost, 4),
        "disagreements": [r for r in rows if not r["agree"]],
    }
    Path(args.json).write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "fields",
                    "agree",
                    "agreement_rate",
                    "stated_kappa",
                    "value_agreement_when_both_stated",
                    "replies_unparsed",
                    "cost_usd_this_run",
                )
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
