"""20261210-apps-panel: a larger real-applications check, judged blind by a panel of open models on Nebius Token
Factory (eval only; nothing here is trained on). Registered in EXPERIMENTS.md before any call.

    python scripts/apps_panel.py define --raw raw.jsonl --out fields.json --env-file ../../.env
    python scripts/apps_panel.py judge  --items items.jsonl --base <replies> --groundex <replies> --out verdicts.jsonl \
        --env-file ../../.env
    python scripts/apps_panel.py report --new <run folder> --old <20261207-public-docs folder>
        --new-items <full-text items> --old-items <full-text items>
        --earlier-items <the 22 real and 14 public full-text items> --out results/apps_panel.json

define: openai/gpt-oss-120b (not a judge) reads each Firecrawl scrape, says whether it holds a filled specimen, gives
crop markers and writes 12 fields (10 stated, 2 not), in the format of scripts/build_public_items.py. Every reply is
kept in <out>.replies.jsonl.
judge: each judge rates every field of the two replies, shown as "reply 1" and "reply 2" (base first on even
positions), without being told which model wrote which; one call per document and judge, every reply kept.
report: per-judge counts, the panel's majority (at least 2 of 3 alike), a paired bootstrap over documents, Fleiss'
kappa, agreement with the earlier sub-agent verdicts on the 14 earlier documents, and a code check of the quotes.
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import gzip
import json
import os
import random
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.client import ChatClient, load_env  # noqa: E402
from groundex.score import parse_reply, read_prediction  # noqa: E402

NEBIUS = "https://api.tokenfactory.nebius.com/v1/"
DEFINER = "openai/gpt-oss-120b"
JUDGES = ["deepseek-ai/DeepSeek-V4-Pro-0813", "zai-org/GLM-5.4", "moonshotai/Kimi-K3.1-Pro"]
VERDICTS = ["correct", "correct_null", "wrong_value", "answered_not_stated", "missed", "quote_not_in_document"]
# USD per million tokens (prompt, completion), from Token Factory's model list (/v1/models?verbose=true), 2026-12-10
PRICES = {
    "openai/gpt-oss-120b": (0.15, 0.60),
    "deepseek-ai/DeepSeek-V4-Pro-0813": (1.32, 3.96),
    "zai-org/GLM-5.4": (1.40, 4.40),
    "moonshotai/Kimi-K3.1-Pro": (2.00, 10.00),
}
TYPES = {"string", "number", "integer", "date", "enum"}

DEFINE_PROMPT = """Below is the text of a public web page or PDF, converted to Markdown by a scraper.

Decide whether it contains a filled-in specimen document: a form, statement, bill, notice, label, letter or certificate
with actual values filled in (names, dates, amounts and so on; fictitious values are fine). Blank forms, instructions,
reading guides and pages that only describe a document are not usable.

If it is usable, return:
- "kind": a short description of the document, for example "Medicare Summary Notice".
- "crop_start" and "crop_end": two short strings (20 to 80 characters) copied exactly from the text, each appearing
  exactly once in it, that mark where the filled specimen starts and ends (crop_start at or before its first value,
  crop_end at or after its last value). The specimen between them must be under 20,000 characters.
- "fields": exactly 12 fields that someone would extract from this kind of document: 10 whose values this specimen
  states, and 2 plausible fields for this kind of document that this specimen does not state. Each field is
  {"name": a specific snake_case name, "type": "string" | "number" | "integer" | "date" | "enum", "options": [...] (enum
  only), "description": one sentence saying exactly what to extract (say which one when the document has several
  similar values), "stated": true or false}.

Reply with one JSON object and nothing else:
{"usable": true or false, "why_not": "...", "kind": "...", "crop_start": "...", "crop_end": "...", "fields": [...]}
If it is not usable, give "why_not" and leave the other values empty.

Text:
<<<
{text}
>>>"""

REPAIR_PROMPT = """Your JSON did not pass a check: {problem}. crop_start and crop_end must each be copied character for
character from the text, each appear exactly once in it, with crop_start before crop_end, and the specimen between them
must be under 20,000 characters (choose a smaller section of the specimen if needed; the fields must then be stated or
not stated within that section). Reply with the corrected JSON object only, in the same format."""

JUDGE_PROMPT = """You are checking two extraction replies against a document. Each reply answers every requested field
with {{"value": ..., "evidence": "..."}} or null. The evidence must be a verbatim quote from the document, copied
character for character (including any table separators such as |).

Document:
<<<
{document}
>>>

Requested fields:
{fields}

Reply 1:
{reply1}

Reply 2:
{reply2}

For every field, rate each reply with exactly one verdict:
- "correct": the document states the field, the value is right, and the evidence is a verbatim quote from the document
  that supports it.
- "correct_null": the reply gives null and the document does not state the field.
- "wrong_value": the document states the field and the reply's value is wrong.
- "answered_not_stated": the reply gives a value, but the document does not state the field.
- "missed": the reply gives null, but the document states the field.
- "quote_not_in_document": the value is right, but the evidence is not a verbatim quote from the document.

Reply with one JSON object and nothing else:
{{"verdicts": [{{"field": "<field name>", "reply": "reply 1" or "reply 2", "verdict": "<verdict>",
"reason": "<one short sentence>"}}, ...]}}
with one entry for every field and each of the two replies ({n} entries in all)."""


def jsonl(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    opener = gzip.open if p.suffix == ".gz" else open
    with opener(p, "rt", encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def first_json(text: str) -> dict[str, Any] | None:
    text = re.sub(r"(?s)<think>.*?</think>", "", text or "")
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        return json.loads(text[a : b + 1])
    except ValueError:
        return None


def client(env_file: str) -> ChatClient:
    load_env(env_file)
    return ChatClient(NEBIUS, os.environ.get("NEBIUS_API_KEY"), timeout=600.0)


# ---------------------------------------------------------------------------------------------------------- define
def check_definition(obj: dict[str, Any], md: str) -> str:
    if not obj.get("usable"):
        return ""
    a, b = obj.get("crop_start") or "", obj.get("crop_end") or ""
    if not a or not b or md.count(a) != 1 or md.count(b) != 1 or md.index(a) > md.index(b):
        return "crop markers not found exactly once, in order"
    if md.index(b) + len(b) - md.index(a) > 20000:
        return "specimen longer than 20,000 characters"
    fields = obj.get("fields") or []
    names = [f.get("name") for f in fields]
    if len(fields) != 12 or len(set(names)) != 12:
        return "not 12 distinct fields"
    if any(not re.fullmatch(r"[a-z][a-z0-9_]*", n or "") for n in names):
        return "a field name is not snake_case"
    if any(f.get("type") not in TYPES for f in fields):
        return "unknown field type"
    if any(f.get("type") == "enum" and not f.get("options") for f in fields):
        return "an enum field has no options"
    if sum(bool(f.get("stated")) for f in fields) != 10:
        return "not 10 stated fields"
    return ""


def cmd_define(args: argparse.Namespace) -> int:
    chat = client(args.env_file)
    raw = [r for r in jsonl(args.raw) if (r.get("markdown") or "").strip()]
    out_replies = Path(args.out + ".replies.jsonl")
    done = {r["source_url"]: r for r in jsonl(out_replies)} if out_replies.exists() else {}

    def one(r: dict[str, Any]) -> dict[str, Any]:
        md = r["markdown"][: args.max_chars]
        res = chat.complete(
            [{"role": "user", "content": DEFINE_PROMPT.replace("{text}", md)}],
            DEFINER,
            temperature=0,
            max_tokens=args.max_tokens,
        )
        return {
            "source_url": r["source_url"],
            "text": res["text"],
            "finish_reason": res["finish_reason"],
            "usage": res.get("usage", {}),
        }

    todo = [r for r in raw if r["source_url"] not in done]
    with cf.ThreadPoolExecutor(args.workers) as pool, open(out_replies, "a", encoding="utf-8", newline="\n") as fh:
        for rep in pool.map(one, todo):
            fh.write(json.dumps(rep, ensure_ascii=False) + "\n")
            done[rep["source_url"]] = rep

    # repair: a usable document whose crop markers or length fail the check gets the problem named and may correct
    # its JSON, up to two more attempts; every attempt is kept (the last record of a document is the one used)
    def repair(job: tuple[dict[str, Any], dict[str, Any], str]) -> dict[str, Any]:
        r, rep, problem = job
        md = r["markdown"][: args.max_chars]
        msgs = [
            {"role": "user", "content": DEFINE_PROMPT.replace("{text}", md)},
            {"role": "assistant", "content": rep["text"]},
            {"role": "user", "content": REPAIR_PROMPT.replace("{problem}", problem)},
        ]
        res = chat.complete(msgs, DEFINER, temperature=0, max_tokens=args.max_tokens)
        return {
            "source_url": r["source_url"],
            "text": res["text"],
            "finish_reason": res["finish_reason"],
            "usage": res.get("usage", {}),
            "attempt": rep.get("attempt", 1) + 1,
            "repairs": problem,
        }

    for _round in range(2):
        jobs = []
        for r in raw:
            rep = done[r["source_url"]]
            obj = first_json(rep["text"]) or {}
            problem = check_definition(obj, r["markdown"]) if obj else ""
            if obj.get("usable") and problem and problem != "not 12 distinct fields" and rep.get("attempt", 1) < 3:
                jobs.append((r, rep, problem))
        if not jobs:
            break
        with cf.ThreadPoolExecutor(args.workers) as pool, open(out_replies, "a", encoding="utf-8", newline="\n") as fh:
            for rep in pool.map(repair, jobs):
                fh.write(json.dumps(rep, ensure_ascii=False) + "\n")
                done[rep["source_url"]] = rep
    docs = []
    for i, r in enumerate(raw):
        rep = done[r["source_url"]]
        obj = first_json(rep["text"]) or {}
        problem = "reply is not JSON" if not obj else check_definition(obj, r["markdown"])
        usable = bool(obj.get("usable")) and not problem
        docs.append(
            {
                "doc": f"{args.prefix}-{i:02d}",
                "source_url": r["source_url"],
                "kind": obj.get("kind", ""),
                "usable": usable,
                "why_not": problem or obj.get("why_not", ""),
                "crop_start": obj.get("crop_start", ""),
                "crop_end": obj.get("crop_end", ""),
                "fields": obj.get("fields") or [],
            }
        )
    Path(args.out).write_text(json.dumps(docs, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                "scrapes": len(raw),
                "usable": sum(d["usable"] for d in docs),
                "reasons": collections.Counter(d["why_not"] for d in docs if not d["usable"]).most_common(8),
            }
        )
    )
    return 0


# ----------------------------------------------------------------------------------------------------------- judge
def field_lines(item: dict[str, Any]) -> str:
    lines = []
    for f in item["fields"]:
        kind = f"enum: {', '.join(f['options'])}" if f["type"] == "enum" else f["type"]
        lines.append(f"- {f['name']} ({kind}): {f['description']}")
    return "\n".join(lines)


def replies(path: str) -> dict[str, str]:
    return {r["id"]: r.get("text") or "" for r in jsonl(path)}


def order_of(position: int) -> list[str]:
    return ["base", "groundex"] if position % 2 == 0 else ["groundex", "base"]


def valid_verdicts(obj: dict[str, Any] | None, names: list[str]) -> list[dict[str, Any]] | None:
    if not obj or not isinstance(obj.get("verdicts"), list):
        return None
    got: dict[tuple[str, str], dict[str, Any]] = {}
    for v in obj["verdicts"]:
        if not isinstance(v, dict):
            return None
        key = (v.get("field"), v.get("reply"))
        if key[0] not in names or key[1] not in ("reply 1", "reply 2") or v.get("verdict") not in VERDICTS:
            return None
        got[key] = {"field": key[0], "reply": key[1], "verdict": v["verdict"], "reason": str(v.get("reason", ""))}
    if len(got) != 2 * len(names):
        return None
    return [got[(n, r)] for n in names for r in ("reply 1", "reply 2")]


def cmd_judge(args: argparse.Namespace) -> int:
    chat = client(args.env_file)
    items = jsonl(args.items)
    reps = {"base": replies(args.base), "groundex": replies(args.groundex)}
    out = Path(args.out)
    done = {(r["doc"], r["judge"]) for r in jsonl(out) if r.get("verdicts")} if out.exists() else set()
    jobs = [(i, it, j) for i, it in enumerate(items) for j in JUDGES if (it["id"], j) not in done]

    def one(job: tuple[int, dict[str, Any], str]) -> dict[str, Any]:
        i, it, judge = job
        order = order_of(i)
        names = [f["name"] for f in it["fields"]]
        prompt = JUDGE_PROMPT.format(
            document=it["document"],
            fields=field_lines(it),
            reply1=reps[order[0]][it["id"]],
            reply2=reps[order[1]][it["id"]],
            n=2 * len(names),
        )
        rec: dict[str, Any] = {"doc": it["id"], "judge": judge, "order": order, "attempts": []}
        for _attempt in range(args.tries):
            res = chat.complete(
                [{"role": "user", "content": prompt}], judge, temperature=0, max_tokens=args.max_tokens
            )
            vs = valid_verdicts(first_json(res["text"]), names)
            rec["attempts"].append(
                {
                    "text": res["text"],
                    "finish_reason": res["finish_reason"],
                    "usage": res.get("usage", {}),
                    "valid": vs is not None,
                }
            )
            if vs is not None:
                rec["verdicts"] = vs
                break
        return rec

    with cf.ThreadPoolExecutor(args.workers) as pool, open(out, "a", encoding="utf-8", newline="\n") as fh:
        for rec in pool.map(one, jobs):
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            print(rec["doc"], rec["judge"], "ok" if rec.get("verdicts") else "INVALID", flush=True)
    return 0


# ---------------------------------------------------------------------------------------------------------- report
def by_model(rec: dict[str, Any]) -> dict[tuple[str, str], str]:
    """(model, field) -> verdict, undoing the reply order."""
    who = {"reply 1": rec["order"][0], "reply 2": rec["order"][1]}
    return {(who[v["reply"]], v["field"]): v["verdict"] for v in rec["verdicts"]}


def fleiss(ratings: list[list[str]]) -> float:
    cats = VERDICTS
    n = len(ratings[0])
    p_j = collections.Counter(c for r in ratings for c in r)
    total = len(ratings) * n
    pe = sum((p_j[c] / total) ** 2 for c in cats)
    pi = [(sum(cnt * (cnt - 1) for cnt in collections.Counter(r).values())) / (n * (n - 1)) for r in ratings]
    pbar = sum(pi) / len(pi)
    return round((pbar - pe) / (1 - pe), 4) if pe < 1 else 1.0


def cohen(a: list[str], b: list[str]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = collections.Counter(a), collections.Counter(b)
    pe = sum(ca[c] * cb[c] for c in set(a) | set(b)) / (n * n)
    return round((po - pe) / (1 - pe), 4) if pe < 1 else 1.0


def panel(recs: list[dict[str, Any]]) -> dict[str, Any]:
    """Majority verdict per (doc, model, field) from the judges' records."""
    per: dict[tuple[str, str, str], dict[str, str]] = collections.defaultdict(dict)
    for r in recs:
        if not r.get("verdicts"):
            continue
        for (m, f), v in by_model(r).items():
            per[(r["doc"], m, f)][r["judge"]] = v
    majority = {}
    for k, votes in per.items():
        top, cnt = collections.Counter(votes.values()).most_common(1)[0]
        majority[k] = top if cnt >= 2 else None
    return {"votes": per, "majority": majority}


def fully_right(v: str | None) -> bool:
    return v in ("correct", "correct_null")


def diff_ci(majority: dict, docs: list[str]) -> dict[str, Any]:
    """Paired bootstrap over documents of the difference in fully-right share (majority, decided fields only)."""
    per_doc = {d: {"base": [0, 0], "groundex": [0, 0]} for d in docs}
    for (d, m, _f), v in majority.items():
        if v is not None and d in per_doc:
            per_doc[d][m][0] += fully_right(v)
            per_doc[d][m][1] += 1
    rng = random.Random(7)

    def share(sample: list[str], m: str) -> float:
        a = sum(per_doc[d][m][0] for d in sample)
        b = sum(per_doc[d][m][1] for d in sample)
        return a / b if b else 0.0

    diffs = sorted(
        share(s, "groundex") - share(s, "base") for s in ([rng.choice(docs) for _ in docs] for _ in range(10000))
    )
    return {
        "point": round(share(docs, "groundex") - share(docs, "base"), 4),
        "ci95": [round(diffs[249], 4), round(diffs[9749], 4)],
        "resamples": 10000,
        "unit": "document",
        "seed": 7,
        "documents": len(docs),
        "shares": {m: round(share(docs, m), 4) for m in ("base", "groundex")},
    }


def summarise(recs: list[dict[str, Any]], docs: list[str]) -> dict[str, Any]:
    p = panel(recs)
    out: dict[str, Any] = {"documents": len(docs)}
    for m in ("base", "groundex"):
        keys = [k for k in p["majority"] if k[1] == m]
        maj = [p["majority"][k] for k in keys]
        decided = [v for v in maj if v is not None]
        out[m] = {
            "fields": len(keys),
            "no_majority": sum(v is None for v in maj),
            "majority_counts": dict(collections.Counter(decided)),
            "fully_right": sum(fully_right(v) for v in decided),
            "fully_right_share_of_decided": round(sum(fully_right(v) for v in decided) / len(decided), 4)
            if decided
            else None,
        }
        out[m]["per_judge"] = {}
        for j in JUDGES:
            vs = [
                v
                for r in recs
                if r["judge"] == j and r.get("verdicts")
                for (mm, _f), v in by_model(r).items()
                if mm == m
            ]
            out[m]["per_judge"][j] = {
                "fields": len(vs),
                "counts": dict(collections.Counter(vs)),
                "fully_right": sum(fully_right(v) for v in vs),
            }
        # a right value, quote checked or not (or rightly null): separates value accuracy from verbatim evidence
        out[m]["right_value_or_rightly_null"] = sum(
            v in ("correct", "quote_not_in_document", "correct_null") for v in decided
        )
    out["difference_fully_right_share"] = diff_ci(p["majority"], docs)
    ratings = [list(votes.values()) for votes in p["votes"].values() if len(votes) == len(JUDGES)]
    out["fleiss_kappa"] = fleiss(ratings) if ratings else None
    out["fields_rated_by_all_judges"] = len(ratings)
    out["unanimous_share"] = round(sum(len(set(r)) == 1 for r in ratings) / len(ratings), 4) if ratings else None
    return out | {"_majority": p["majority"]}


def code_quote_check(items: list[dict[str, Any]], reps: dict[str, dict[str, str]], majority: dict) -> dict[str, Any]:
    """For answered fields whose majority verdict says the value is right (correct or quote_not_in_document): is the
    quote in the document verbatim, by code? Agreement with the panel's quote verdict. A reply that does not parse has
    no quote a program can read, so it is left out (counted in skipped_replies)."""
    agree = disagree = skipped = 0
    for it in items:
        for m in ("base", "groundex"):
            obj = parse_reply(reps[m].get(it["id"], ""))
            if obj is None:
                skipped += 1
                continue
            for f in it["fields"]:
                v = majority.get((it["id"], m, f["name"]))
                if v not in ("correct", "quote_not_in_document"):
                    continue
                _value, quote = read_prediction(obj, f["name"])
                verbatim = isinstance(quote, str) and bool(quote) and quote in it["document"]
                if verbatim == (v == "correct"):
                    agree += 1
                else:
                    disagree += 1
    n = agree + disagree
    return {
        "fields": n,
        "code_agrees_with_panel": agree,
        "share": round(agree / n, 4) if n else None,
        "skipped_replies": skipped,
    }


IMPLIES_STATED = {"correct", "wrong_value", "missed", "quote_not_in_document"}
IMPLIES_UNSTATED = {"correct_null", "answered_not_stated"}


def definer_vs_judges(items: list[dict[str, Any]], majority: dict) -> dict[str, Any]:
    """The definer's planned split (10 stated, 2 not) against the judges: a field counts as judged unstated (or
    stated) when both models' majority verdicts imply it."""
    out = {
        "planned_stated": 0,
        "planned_unstated": 0,
        "planned_stated_judged_unstated": 0,
        "planned_unstated_judged_stated": 0,
    }
    for it in items:
        stated = {k for k, v in (it.get("stated") or {}).items() if v}  # build_public_items: {field: bool}
        for f in it["fields"]:
            vs = [majority.get((it["id"], m, f["name"])) for m in ("base", "groundex")]
            if f["name"] in stated:
                out["planned_stated"] += 1
                out["planned_stated_judged_unstated"] += all(v in IMPLIES_UNSTATED for v in vs)
            else:
                out["planned_unstated"] += 1
                out["planned_unstated_judged_stated"] += all(v in IMPLIES_STATED for v in vs)
    return out


def shingles(text: str, n: int = 5) -> set[tuple[str, ...]]:
    w = re.findall(r"\w+", text.lower())
    return {tuple(w[i : i + n]) for i in range(max(0, len(w) - n + 1))}


def overlap_with_earlier(items: list[dict[str, Any]], earlier: list[dict[str, Any]], floor: float = 0.2) -> list[dict]:
    """For each new document, the share of its word 5-grams found in an earlier evaluation document (the 22 real and
    the 14 public ones), where that share is at least `floor`."""
    prev = [(e["id"], shingles(e.get("document") or "")) for e in earlier if e.get("document")]
    rows = []
    for it in items:
        s = shingles(it["document"])
        if not s:
            continue
        for eid, es in prev:
            share = len(s & es) / len(s)
            if share >= floor:
                rows.append({"new": it["id"], "earlier": eid, "share_of_new_5grams": round(share, 4)})
    return sorted(rows, key=lambda r: -r["share_of_new_5grams"])


def unparseable_as_wrong(items: list[dict[str, Any]], reps: dict[str, dict[str, str]], majority: dict) -> dict:
    """Post hoc (not registered): the judges rate a reply's fields as written, but a program reading the reply would
    get nothing from one that does not parse as one JSON object with exactly the requested keys. Here every field of
    such a reply counts as not fully right."""
    out = {}
    for m in ("base", "groundex"):
        bad_docs, right, decided = [], 0, 0
        for it in items:
            obj = parse_reply(reps[m].get(it["id"], ""))
            ok = isinstance(obj, dict) and set(obj) == {f["name"] for f in it["fields"]}
            if not ok:
                bad_docs.append(it["id"])
            for f in it["fields"]:
                v = majority.get((it["id"], m, f["name"]))
                if v is None:
                    continue
                decided += 1
                right += ok and fully_right(v)
        out[m] = {
            "unparseable_replies": bad_docs,
            "fully_right": right,
            "decided": decided,
            "fully_right_share": round(right / decided, 4) if decided else None,
        }
    out["status"] = "post-hoc analysis, not registered"
    return out


def cmd_report(args: argparse.Namespace) -> int:
    new, old = Path(args.new), Path(args.old)
    out: dict[str, Any] = {
        "what": "20261210-apps-panel: base and groundex replies on new public specimen documents "
        "(found and scraped with Firecrawl), judged blind by three open models on Nebius Token "
        "Factory; the same panel also rated the 14 documents of 20261207-public-docs",
        "judges": JUDGES,
        "definer": DEFINER,
        "verdict_kinds": VERDICTS,
    }
    # the full-text item files are passed in: a document whose text is not redistributed is only a pointer in the
    # published copy, and the code check of the quotes needs the text
    sets = (
        ("new_documents", new, Path(args.new_items), new / "verdicts-new.jsonl"),
        ("earlier_14_documents", old, Path(args.old_items), new / "verdicts-old.jsonl"),
    )
    for name, folder, items_file, verdicts_file in sets:
        items = jsonl(items_file)
        recs = jsonl(verdicts_file)
        s = summarise(recs, [it["id"] for it in items])
        majority = s.pop("_majority")
        rp = {
            "base": replies(str(next(folder.glob("*base*/*/replies-*.jsonl*")))),
            "groundex": replies(str(next(folder.glob("*groundex*/*/replies-*.jsonl*")))),
        }
        s["code_quote_check"] = code_quote_check(items, rp, majority)
        s["posthoc_unparseable_replies_as_wrong"] = unparseable_as_wrong(items, rp, majority)
        s["invalid_judge_calls"] = sum(1 for r in recs if not r.get("verdicts"))
        if name == "new_documents":
            s["definer_split_vs_judges"] = definer_vs_judges(items, majority) | {
                "status": "post-hoc analysis, not registered"
            }
            earlier = [e for f in args.earlier_items for e in jsonl(f)]
            ov = overlap_with_earlier(items, earlier)
            s["overlap_with_earlier_documents"] = {
                "what": "share of a new document's word 5-grams found in one of the 22 real or 14 public documents "
                "evaluated before (shares of 0.2 and above); the registration excluded those documents, but no code "
                "checked new documents against them (an exact copy, app-00, reached the definer and was dropped only "
                "by the crop check)",
                "earlier_documents_compared": sum(1 for e in earlier if e.get("document")),
                "rows": ov,
            }
            drop = sorted({r["new"] for r in ov if r["share_of_new_5grams"] >= 0.25})
            s["posthoc_without_overlapping_documents"] = {
                "status": "post-hoc analysis, not registered",
                "left_out": drop,
                "difference_fully_right_share": diff_ci(majority, [it["id"] for it in items if it["id"] not in drop]),
            }
        if name == "earlier_14_documents":
            key = json.loads((old / "judge-key.json").read_text(encoding="utf-8"))
            earlier = {}
            for v in jsonl(old / "verdicts.jsonl.gz"):
                earlier[(v["doc"], key[v["doc"]][v["reply"]], v["field"])] = v["verdict"]
            pairs = [(earlier[k], majority[k]) for k in earlier if majority.get(k) is not None]
            s["agreement_with_earlier_verdicts"] = {
                "fields": len(pairs),
                "identical": sum(a == b for a, b in pairs),
                "share": round(sum(a == b for a, b in pairs) / len(pairs), 4) if pairs else None,
                "cohen_kappa": cohen([a for a, _ in pairs], [b for _, b in pairs]) if pairs else None,
                "fully_right_agreement": round(sum(fully_right(a) == fully_right(b) for a, b in pairs) / len(pairs), 4)
                if pairs
                else None,
            }
        out[name] = s
    usage = collections.Counter()
    for f in new.glob("verdicts-*.jsonl"):
        for r in jsonl(f):
            for a in r["attempts"]:
                for k in ("prompt_tokens", "completion_tokens"):
                    usage[(r["judge"], k)] += int((a.get("usage") or {}).get(k) or 0)
    out["judge_tokens"] = {j: {k: usage[(j, k)] for k in ("prompt_tokens", "completion_tokens")} for j in JUDGES}
    dfn = collections.Counter()
    for r in jsonl(new / "define-replies.jsonl"):
        for k in ("prompt_tokens", "completion_tokens"):
            dfn[k] += int((r.get("usage") or {}).get(k) or 0)
    out["definer_tokens"] = dict(dfn)
    # cost at the catalog prices (USD per million tokens, prompt / completion), as the Token Factory model list
    # (/v1/models?verbose=true) gave them on 2026-12-10; cached-prompt discounts are ignored, so this is an upper bound
    cost = {
        m: (usage[(m, "prompt_tokens")] * PRICES[m][0] + usage[(m, "completion_tokens")] * PRICES[m][1]) / 1e6
        for m in JUDGES
    }
    cost[DEFINER] = (dfn["prompt_tokens"] * PRICES[DEFINER][0] + dfn["completion_tokens"] * PRICES[DEFINER][1]) / 1e6
    out["token_factory_cost_usd"] = {
        "prices_per_million": {m: list(PRICES[m]) for m in PRICES},
        "by_model": {m: round(v, 2) for m, v in cost.items()},
        "total": round(sum(cost.values()), 2),
        "note": "upper bound at catalog prices; cached-prompt discounts ignored",
    }
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                k: (
                    v
                    if not isinstance(v, dict)
                    else {
                        kk: vv
                        for kk, vv in v.items()
                        if kk
                        in (
                            "base",
                            "groundex",
                            "difference_fully_right_share",
                            "fleiss_kappa",
                            "agreement_with_earlier_verdicts",
                        )
                    }
                )
                for k, v in out.items()
                if k in ("new_documents", "earlier_14_documents")
            },
            indent=1,
        )[:4000]
    )
    return 0


POINTER_HOSTS = {
    "static.nhtsa.gov": "a Part 573 recall report written and filed by the vehicle or equipment manufacturer",
    "www.sec.gov": "a Form 4 filed with the SEC by the reporting person",
}
# documents on a federal site that a private party wrote (found by reading them; the host alone cannot tell)
POINTER_IDS = {
    "app-24": "a manufacturer's safety data sheet (brand masked) shown in an OSHA handout",
}


def cmd_publish(args: argparse.Namespace) -> int:
    """The repository copy of the items: full text for documents written by US federal agencies (public domain);
    documents written by private filers keep their crop markers and the SHA-256 of the scored text instead, and can
    be rebuilt from the source with Firecrawl (the text is not ours to redistribute)."""
    crops = {d["doc"]: d for d in json.loads(Path(args.fields).read_text(encoding="utf-8"))}
    out, kept, pointers = [], 0, 0
    for it in jsonl(args.items):
        host = urlparse(it["source_url"]).netloc
        row = dict(it)
        why = POINTER_IDS.get(it["id"]) or POINTER_HOSTS.get(host)
        if why:
            row["document"] = None
            row["license"] = f"not redistributed: {why}"
            row["pointer"] = {
                "crop": {"start": crops[it["id"]]["crop_start"], "end": crops[it["id"]]["crop_end"]},
                "sha256": it["sha256"],
            }
            pointers += 1
        else:
            row["license"] = "US federal government work (public domain)"
            kept += 1
        out.append(row)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        for row in out:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"items": len(out), "full_text": kept, "pointers": pointers}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pb = sub.add_parser("publish")
    pb.add_argument("--items", required=True)
    pb.add_argument("--fields", required=True)
    pb.add_argument("--out", required=True)
    d = sub.add_parser("define")
    d.add_argument("--raw", required=True)
    d.add_argument("--out", required=True)
    d.add_argument("--env-file", default="")
    d.add_argument("--max-chars", type=int, default=60000)
    d.add_argument("--max-tokens", type=int, default=12000)
    d.add_argument("--prefix", default="app", help="document id prefix (20261211-business-docs uses biz)")
    d.add_argument("--workers", type=int, default=6)
    j = sub.add_parser("judge")
    j.add_argument("--items", required=True)
    j.add_argument("--base", required=True)
    j.add_argument("--groundex", required=True)
    j.add_argument("--out", required=True)
    j.add_argument("--env-file", default="")
    j.add_argument("--max-tokens", type=int, default=16000)
    j.add_argument("--tries", type=int, default=2)
    j.add_argument("--workers", type=int, default=6)
    r = sub.add_parser("report")
    r.add_argument("--new", required=True)
    r.add_argument("--old", required=True)
    r.add_argument("--new-items", required=True)
    r.add_argument("--old-items", required=True)
    r.add_argument(
        "--earlier-items", nargs="+", required=True, help="full-text items of the 22 real and 14 public sets"
    )
    r.add_argument("--out", required=True)
    args = ap.parse_args()
    return {"define": cmd_define, "judge": cmd_judge, "report": cmd_report, "publish": cmd_publish}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
