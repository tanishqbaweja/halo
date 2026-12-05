"""Deterministic scoring: no model, no judge. Shared by the eval and by the RL reward."""

from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from typing import Any

from .core import MAX_EVIDENCE_CHARS
from .text import loose_key

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_HONORIFIC = re.compile(r"^(dr|mr|mrs|ms|miss|mx|prof|sir|dame)\.?\s+", re.IGNORECASE)
_CREDENTIAL = re.compile(r"[,\s]+(md|m\.d\.|phd|ph\.d\.|mbbs|dds|frcp)\.?$", re.IGNORECASE)
MISSING = object()


def parse_reply(text: str) -> dict[str, Any] | None:
    """The JSON object in a reply, or None. Code fences and text around the object are tolerated."""
    text = _FENCE.sub("", text.strip())
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        obj = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def _number(x: Any) -> float | None:
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x) if math.isfinite(x) else None
    if isinstance(x, str):
        s = x.strip().replace(",", "").replace(" ", "")
        try:
            v = float(s)
        except ValueError:
            return None
        return v if math.isfinite(v) else None
    return None


def value_matches(ftype: str, pred: Any, gold: Any) -> bool:
    if pred is None:
        return False
    if ftype == "string":
        p = loose_key(_CREDENTIAL.sub("", _HONORIFIC.sub("", str(pred).strip())))
        g = loose_key(_CREDENTIAL.sub("", _HONORIFIC.sub("", str(gold).strip())))
        # the same words in another order also count ("Sharma, Priya" = "Priya Sharma")
        # the same words in another order also count ("Sharma, Priya" = "Priya Sharma"), and so does the same text
        # with its spaces dropped or moved ("NL47 NIMB 1756" = "NL47NIMB1756", a phone number without its gaps)
        return g != "" and (
            p == g or sorted(p.split()) == sorted(g.split()) or p.replace(" ", "") == g.replace(" ", "")
        )
    if ftype == "date":
        return isinstance(pred, str) and pred.strip() == gold
    if ftype == "number":
        v = _number(pred)
        return v is not None and abs(v - float(gold)) <= 0.005 + 1e-9 * abs(float(gold))
    if ftype == "integer":
        v = _number(pred)
        return v is not None and v == int(gold)
    if ftype == "enum":
        return isinstance(pred, str) and pred.strip().casefold() == str(gold).casefold()
    raise ValueError(ftype)


def squash_map(document: str) -> tuple[str, list[int]]:
    """`squash(document)` plus, for each of its characters, the index of the character it came from."""
    out: list[str] = []
    idx: list[int] = []
    in_ws = False
    for i, ch in enumerate(document):
        if ch.isspace():
            if not in_ws and out:
                out.append(" ")
                idx.append(i)
            in_ws = True
            continue
        in_ws = False
        out.append(ch)
        idx.append(i)
    if out and out[-1] == " ":
        out.pop()
        idx.pop()
    return "".join(out), idx


def compact_map(document: str) -> tuple[str, list[int]]:
    """The document with every whitespace character removed, plus the original index of each remaining character."""
    idx = [i for i, ch in enumerate(document) if not ch.isspace()]
    return "".join(document[i] for i in idx), idx


def evidence_ok(
    evidence: Any, document: str, anchors: list[list[int]], compacted: tuple[str, list[int]] | None = None
) -> bool:
    """The evidence is short, copied verbatim from the document (whitespace is ignored entirely, since text pulled
    from PDFs and scans puts it anywhere), and covers a place where the document states this field (one of its
    `anchors`), so quoting the right number from the wrong line fails."""
    if not isinstance(evidence, str):
        return False
    if not squash_map(evidence)[0] or len(squash_map(evidence)[0]) > MAX_EVIDENCE_CHARS:
        return False
    ev = compact_map(evidence)[0]
    sq, idx = compacted or compact_map(document)
    pos = sq.find(ev)
    while pos != -1:
        o_start, o_end = idx[pos], idx[pos + len(ev) - 1] + 1
        if any(o_start <= s and e <= o_end for s, e in anchors):
            return True
        pos = sq.find(ev, pos + 1)
    return False


def read_prediction(obj: dict[str, Any] | None, name: str) -> tuple[Any, Any]:
    """(value, evidence) for one field; value None means the model said null or gave nothing."""
    if obj is None:
        return None, None
    p = obj.get(name, MISSING)
    if p is MISSING or p is None:
        return None, None
    if isinstance(p, dict):
        return p.get("value"), p.get("evidence")
    return p, None  # a bare value: it can earn value credit, never evidence credit


def score_item(item: dict[str, Any], reply: str) -> dict[str, Any]:
    """Per-field outcomes for one reply."""
    obj = parse_reply(reply)
    names = [f["name"] for f in item["fields"]]
    keys_ok = obj is not None and list(obj.keys()) == names
    compacted = compact_map(item["document"])
    fields = []
    for f in item["fields"]:
        g = item["gold"][f["name"]]
        value, evidence = read_prediction(obj, f["name"])
        predicted = value is not None
        if g is None:
            outcome = "hallucinated" if predicted else "correct_null"
            fields.append(
                {"name": f["name"], "outcome": outcome, "value_ok": not predicted, "strict_ok": not predicted}
            )
            continue
        v_ok = predicted and value_matches(f["type"], value, g["value"])
        e_ok = v_ok and evidence_ok(evidence, item["document"], g["anchors"] + g.get("alt_anchors", []), compacted)
        if not predicted:
            outcome = "missed"
        elif not v_ok:
            outcome = "wrong_value"
        elif not e_ok:
            outcome = "bad_evidence"
        else:
            outcome = "correct"
        fields.append({"name": f["name"], "outcome": outcome, "value_ok": v_ok, "strict_ok": v_ok and e_ok})
    return {
        "id": item["id"],
        "family": item["family"],
        "json_ok": obj is not None,
        "keys_ok": keys_ok,
        "exact": all(x["strict_ok"] for x in fields),
        "fields": fields,
    }


def _f1(tp: int, fp: int, fn: int) -> float:
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 1.0


def aggregate(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Micro-averaged metrics over every field of every item, plus a per-family strict F1."""

    def counts(rs: list[dict[str, Any]]) -> dict[str, int]:
        c: dict[str, int] = defaultdict(int)
        for r in rs:
            for x in r["fields"]:
                c[x["outcome"]] += 1
        return c

    def f1s(c: dict[str, int]) -> tuple[float, float]:
        tp = c["correct"]
        tp_v = c["correct"] + c["bad_evidence"]
        # a wrong or badly-evidenced value is both a false positive and a false negative
        strict = _f1(
            tp,
            c["hallucinated"] + c["wrong_value"] + c["bad_evidence"],
            c["missed"] + c["wrong_value"] + c["bad_evidence"],
        )
        value = _f1(tp_v, c["hallucinated"] + c["wrong_value"], c["missed"] + c["wrong_value"])
        return strict, value

    c = counts(results)
    strict, value = f1s(c)
    present = c["correct"] + c["bad_evidence"] + c["wrong_value"] + c["missed"]
    absent = c["correct_null"] + c["hallucinated"]
    by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in results:
        by_family[r["family"]].append(r)
    n = len(results) or 1
    return {
        "items": len(results),
        "strict_f1": round(strict, 4),
        "value_f1": round(value, 4),
        "hallucination_rate": round(c["hallucinated"] / absent, 4) if absent else None,
        "miss_rate": round(c["missed"] / present, 4) if present else None,
        "evidence_ok_rate": round(c["correct"] / (c["correct"] + c["bad_evidence"]), 4)
        if c["correct"] + c["bad_evidence"]
        else None,
        "json_ok_rate": round(sum(r["json_ok"] for r in results) / n, 4),
        "keys_ok_rate": round(sum(r["keys_ok"] for r in results) / n, 4),
        "doc_exact_rate": round(sum(r["exact"] for r in results) / n, 4),
        "outcomes": dict(sorted(c.items())),
        "by_family": {k: round(f1s(counts(v))[0], 4) for k, v in sorted(by_family.items())},
    }
