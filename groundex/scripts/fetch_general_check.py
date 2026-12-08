"""Fetch the small public sets of our general-skills pre-check (instruction following, knowledge, math, tool use).

    python scripts/fetch_general_check.py --out data/general_check

- gsm8k.jsonl: 200 GSM8K test questions (MIT), fixed spread of offsets.
- mmlu.jsonl: MMLU test questions (MIT), 5 per subject (20 with --large). A subject whose fetch fails is skipped and
  printed: the committed files hold 55 of the 57 subjects (275 and 1,100 items).
- ifeval.jsonl: all 541 IFEval prompts (Apache-2.0).
- tools.jsonl: 200 BFCL v4 "simple_python" function-calling items with their possible answers (Apache-2.0).
These are the stand-ins for the judges' private general check; the judges' exact sets are not public.

With --large (added 2026-12-07; written to its own folder, data/general_check_large) the sets are bigger and pinned:
all 1,319 GSM8K test questions, 20 MMLU test questions per subject, all IFEval prompts and every BFCL v4
"simple_python" item, read at the dataset revisions and the gorilla commit in LARGE_SOURCES (also written to
sources.json).
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://datasets-server.huggingface.co"
BFCL = "https://raw.githubusercontent.com/ShishirPatil/gorilla/main/berkeley-function-call-leaderboard/bfcl_eval/data"
LARGE_SOURCES = {
    "openai/gsm8k": "740312add88f781978c0658806c59bc2815b9866",
    "cais/mmlu": "c30699e8356da336a370243923dbaf21066bb9fe",
    "google/IFEval": "966cd89545d6b6acfd7638bc708b98261ca58e84",
    "ShishirPatil/gorilla": "58f57e9124ea981403792dd51e00a6577e621fae",
}


def get(url: str) -> bytes:
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except OSError:
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"could not fetch {url}")


def rows(dataset: str, config: str, split: str, offset: int, length: int, revision: str = "") -> list[dict]:
    params = {"dataset": dataset, "config": config, "split": split, "offset": offset, "length": length}
    if revision:
        params["revision"] = revision
    q = urllib.parse.urlencode(params)
    return [x["row"] for x in json.loads(get(f"{API}/rows?{q}"))["rows"]]


def jsonl_lines(raw: bytes) -> list[dict]:
    return [json.loads(x) for x in raw.decode("utf-8").splitlines() if x.strip()]


def write_jsonl(path: Path, xs: list[dict]) -> None:
    path.write_text("".join(json.dumps(x) + "\n" for x in xs), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--large", action="store_true", help="the bigger, pinned sets (see the module docstring)")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rev = LARGE_SOURCES if args.large else {}
    bfcl = BFCL.replace("/main/", "/" + LARGE_SOURCES["ShishirPatil/gorilla"] + "/") if args.large else BFCL

    gsm = []
    spans = [(off, 100) for off in range(0, 1319, 100)] if args.large else [(off, 20) for off in range(0, 1300, 130)]
    for off, length in spans:
        for i, r in enumerate(rows("openai/gsm8k", "main", "test", off, length, rev.get("openai/gsm8k", ""))):
            gold = r["answer"].split("####")[-1].strip().replace(",", "")
            gsm.append({"id": f"gsm8k-test-{off + i}", "question": r["question"], "answer": gold})
    write_jsonl(out / "gsm8k.jsonl", gsm)

    subjects = [
        s["config"]
        for s in json.loads(get(f"{API}/splits?dataset=cais%2Fmmlu"))["splits"]
        if s["split"] == "test" and s["config"] not in ("all", "auxiliary_train")
    ]
    mmlu, skipped = [], []
    for subj in sorted(set(subjects)):
        time.sleep(0.5)
        try:
            got = rows("cais/mmlu", subj, "test", 0, 20 if args.large else 5, rev.get("cais/mmlu", ""))
        except RuntimeError:
            skipped.append(subj)
            continue
        for i, r in enumerate(got):
            mmlu.append(
                {
                    "id": f"mmlu-{subj}-{i}",
                    "subject": subj,
                    "question": r["question"],
                    "choices": r["choices"],
                    "answer": "ABCD"[r["answer"]],
                }
            )
    if skipped:
        print("MMLU subjects skipped (fetch failed):", skipped)
    write_jsonl(out / "mmlu.jsonl", mmlu)

    ife = []
    for off in range(0, 541, 100):
        for r in rows("google/IFEval", "default", "train", off, 100, rev.get("google/IFEval", "")):
            ife.append(
                {
                    "id": f"ifeval-{r['key']}",
                    "key": r["key"],
                    "prompt": r["prompt"],
                    "instruction_id_list": r["instruction_id_list"],
                    "kwargs": r["kwargs"],
                }
            )
    write_jsonl(out / "ifeval.jsonl", ife)

    qs = jsonl_lines(get(f"{bfcl}/BFCL_v4_simple_python.json"))
    ans = {a["id"]: a["ground_truth"] for a in jsonl_lines(get(f"{bfcl}/possible_answer/BFCL_v4_simple_python.json"))}
    tools = [
        {"id": q["id"], "question": q["question"], "function": q["function"], "ground_truth": ans[q["id"]]}
        for q in (qs if args.large else qs[:200])
        if q["id"] in ans
    ]
    write_jsonl(out / "tools.jsonl", tools)
    if args.large:
        (out / "sources.json").write_text(json.dumps(LARGE_SOURCES, indent=1) + "\n", encoding="utf-8")
    print(
        {"gsm8k": len(gsm), "mmlu": len(mmlu), "subjects": len(set(subjects)), "ifeval": len(ife), "tools": len(tools)}
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
