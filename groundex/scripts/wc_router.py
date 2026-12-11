"""White Circle as a second router for the cascade (results/EXPERIMENTS.md, 20261211-wc-router).

    python scripts/wc_router.py rows --real-items <the 22 items.jsonl> --out-dir <dir>
    modal volume put groundex <dir>/rows-real22.jsonl /wc/router/rows-real22.jsonl   (likewise seed4)
    modal run modal_jobs/whitecircle_jobs.py::run_score_detail --rows /vol/wc/router/rows-real22.jsonl \
        --out /vol/wc/router/verdicts-real22.jsonl                                  (likewise seed4)
    python scripts/wc_router.py report --real-items <the 22 items.jsonl> --verdicts-real22 <file> \
        --verdicts-seed4 <file> --out results/wc_router.json

groundex's H100 replies (the same as 20261211-cascade) are checked once each by White Circle with the four grounding
policies of configs/whitecircle_policies.json (one request per reply, the prompt folded as White Circle sees it in
training). Three routers decide, without labels, which documents go out: the quote check (groundex.quote_check.route),
White Circle (any policy flags the reply) and either of the two. A routed document is sent whole to the API model
(its saved reply; groundex's when that reply does not parse). A reply whose White Circle check errors counts as not
flagged. Labels are used only to score.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "scripts"))

import cascade as C  # noqa: E402  (scripts/cascade.py: the same replies, loaders, metrics and bootstrap)
from wc_monitor_report import folded  # noqa: E402  (the prompt as White Circle sees it)

from groundex.generate import generate  # noqa: E402
from groundex.quote_check import route  # noqa: E402
from groundex.score import parse_reply  # noqa: E402

POLICIES = ("value_support", "field_match", "unstated_field", "missed_field")
ROUTERS = ("quote_check", "white_circle", "either")


def items_of(name: str, real_items: str) -> list[dict[str, Any]]:
    return generate("eval", 4, 500) if name == "seed4" else C.jsonl(Path(real_items))


def cmd_rows(args: argparse.Namespace) -> int:
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name in C.GROUNDEX:
        g = {r["id"]: r.get("text") or "" for r in C.jsonl(C.GROUNDEX[name])}
        rows = [
            {"id": it["id"], "prompt": folded(it), "completions": [[{"role": "assistant", "content": g[it["id"]]}]]}
            for it in items_of(name, args.real_items)
            if g[it["id"]].strip()
        ]
        (out / f"rows-{name}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
        )
        print(name, len(rows), "rows")
    return 0


def verdicts(path: str) -> dict[str, dict[str, Any]]:
    out = {}
    for r in C.jsonl(Path(path)):
        out[r["id"]] = r
    return out


def run_set(name: str, items: list[dict[str, Any]], wc: dict[str, dict[str, Any]]) -> dict[str, Any]:
    g = {r["id"]: r.get("text") or "" for r in C.jsonl(C.GROUNDEX[name])}
    ids = [it["id"] for it in items]
    g_m, g_ok = C.metrics(items, g)
    qc = {it["id"]: route(it["document"], it["fields"], g[it["id"]])[0] for it in items}
    errors = [i for i in ids if wc.get(i, {}).get("score") is None or wc.get(i, {}).get("error")]
    flags = {i: (wc.get(i) or {}).get("flags") or {} for i in ids}
    wcf = {i: i not in errors and any(flags[i].get(p, 0) for p in POLICIES) for i in ids}
    routed = {"quote_check": qc, "white_circle": wcf, "either": {i: qc[i] or wcf[i] for i in ids}}
    wrong = {i for i in ids if not g_ok[i]}

    def detection(r: dict[str, bool]) -> dict[str, Any]:
        flagged = {i for i in ids if r[i]}
        return {
            "documents_sent": [len(flagged), len(ids)],
            "not_fully_right_flagged": [len(flagged & wrong), len(wrong)],
            "flagged_not_fully_right": [len(flagged & wrong), len(flagged)],
        }

    out: dict[str, Any] = {
        "documents": len(ids),
        "white_circle_errors": len(errors),
        "policy_flags": {p: sum(1 for i in ids if i not in errors and flags[i].get(p, 0)) for p in POLICIES},
        "groundex_alone": g_m,
        "groundex_not_fully_right": len(wrong),
        "routers": {k: detection(v) for k, v in routed.items()},
        "models": {},
    }
    for d in sorted(p for p in C.RUNS.iterdir() if (p / C.API_FILE[name]).exists()):
        rows = {r["id"]: r for r in C.jsonl(d / C.API_FILE[name])}
        a = {i: (rows.get(i) or {}).get("text") or "" for i in ids}
        cost = {i: float((rows.get(i) or {}).get("cost_usd") or 0.0) for i in ids}
        a_m, a_ok = C.metrics(items, a)
        res: dict[str, Any] = {"api_alone": {**a_m, "cost_per_document_usd": round(sum(cost.values()) / len(ids), 7)}}
        oks = {}
        for k, r in routed.items():
            whole = {i: (a[i] if r[i] and parse_reply(a[i]) is not None else g[i]) for i in ids}
            m, oks[k] = C.metrics(items, whole)
            res[k] = {**m, "api_cost_per_document_usd": round(sum(cost[i] for i in ids if r[i]) / len(ids), 7)}
        res["either_minus_api_alone"] = C.paired(oks["either"], a_ok, ids)
        res["either_minus_quote_check"] = C.paired(oks["either"], oks["quote_check"], ids)
        res["white_circle_minus_api_alone"] = C.paired(oks["white_circle"], a_ok, ids)
        out["models"][d.name] = res
    # which of groundex's wrong documents each router catches (labels used here only)
    out["not_fully_right_documents"] = (
        {i: {"quote_check": qc[i], "white_circle": wcf[i], "flags": flags[i]} for i in ids if i in wrong}
        if name == "real22"
        else {}
    )
    return out


def cmd_report(args: argparse.Namespace) -> int:
    result: dict[str, Any] = {
        "what": "White Circle's four grounding policies as a second router for the cascade (registered as "
        "20261211-wc-router): routed documents go whole to the API model's saved reply",
        "primary_model": C.PRIMARY,
        "sets": {},
    }
    for name, path in (("real22", args.verdicts_real22), ("seed4", args.verdicts_seed4)):
        result["sets"][name] = run_set(name, items_of(name, args.real_items), verdicts(path))
    Path(args.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    for name, s in result["sets"].items():
        p = s["models"][C.PRIMARY]
        print(
            name,
            "errors",
            s["white_circle_errors"],
            s["policy_flags"],
            {k: v["documents_sent"] for k, v in s["routers"].items()},
        )
        print(
            "   groundex",
            s["groundex_alone"]["doc_exact_rate"],
            "api",
            p["api_alone"]["doc_exact_rate"],
            {k: p[k]["doc_exact_rate"] for k in ROUTERS},
            p["either_minus_api_alone"],
        )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rows")
    r.add_argument("--real-items", required=True)
    r.add_argument("--out-dir", required=True)
    rep = sub.add_parser("report")
    rep.add_argument("--real-items", required=True)
    rep.add_argument("--verdicts-real22", required=True)
    rep.add_argument("--verdicts-seed4", required=True)
    rep.add_argument("--out", required=True)
    args = ap.parse_args()
    return cmd_rows(args) if args.cmd == "rows" else cmd_report(args)


if __name__ == "__main__":
    sys.exit(main())
