"""Fetch the small public sets of our general-skills pre-check (instruction following, knowledge, math, tool use).

    python scripts/fetch_general_check.py --out data/general_check

- gsm8k.jsonl: 200 GSM8K test questions (MIT), fixed spread of offsets.
- mmlu.jsonl: 285 MMLU test questions (MIT), 5 from each of the 57 subjects.
- ifeval.jsonl: all 541 IFEval prompts (Apache-2.0).
- tools.jsonl: 200 BFCL v4 "simple_python" function-calling items with their possible answers (Apache-2.0).
These are the stand-ins for the judges' private general check; the judges' exact sets are not public.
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


def get(url: str) -> bytes:
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except OSError:
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"could not fetch {url}")


def rows(dataset: str, config: str, split: str, offset: int, length: int) -> list[dict]:
    q = urllib.parse.urlencode(
        {"dataset": dataset, "config": config, "split": split, "offset": offset, "length": length}
    )
    return [x["row"] for x in json.loads(get(f"{API}/rows?{q}"))["rows"]]


def jsonl_lines(raw: bytes) -> list[dict]:
    return [json.loads(x) for x in raw.decode("utf-8").splitlines() if x.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    gsm = []
    for off in range(0, 1300, 130):
        for i, r in enumerate(rows("openai/gsm8k", "main", "test", off, 20)):
            gold = r["answer"].split("####")[-1].strip().replace(",", "")
            gsm.append({"id": f"gsm8k-test-{off + i}", "question": r["question"], "answer": gold})
    (out / "gsm8k.jsonl").write_text("".join(json.dumps(x) + "\n" for x in gsm), encoding="utf-8")

    subjects = [
        s["config"]
        for s in json.loads(get(f"{API}/splits?dataset=cais%2Fmmlu"))["splits"]
        if s["split"] == "test" and s["config"] not in ("all", "auxiliary_train")
    ]
    mmlu, skipped = [], []
    for subj in sorted(set(subjects)):
        time.sleep(0.5)
        try:
            got = rows("cais/mmlu", subj, "test", 0, 5)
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
    (out / "mmlu.jsonl").write_text("".join(json.dumps(x) + "\n" for x in mmlu), encoding="utf-8")

    ife = []
    for off in range(0, 541, 100):
        for r in rows("google/IFEval", "default", "train", off, 100):
            ife.append(
                {
                    "id": f"ifeval-{r['key']}",
                    "key": r["key"],
                    "prompt": r["prompt"],
                    "instruction_id_list": r["instruction_id_list"],
                    "kwargs": r["kwargs"],
                }
            )
    (out / "ifeval.jsonl").write_text("".join(json.dumps(x) + "\n" for x in ife), encoding="utf-8")

    qs = jsonl_lines(get(f"{BFCL}/BFCL_v4_simple_python.json"))
    ans = {a["id"]: a["ground_truth"] for a in jsonl_lines(get(f"{BFCL}/possible_answer/BFCL_v4_simple_python.json"))}
    tools = [
        {"id": q["id"], "question": q["question"], "function": q["function"], "ground_truth": ans[q["id"]]}
        for q in qs[:200]
        if q["id"] in ans
    ]
    (out / "tools.jsonl").write_text("".join(json.dumps(x) + "\n" for x in tools), encoding="utf-8")
    print(
        {"gsm8k": len(gsm), "mmlu": len(mmlu), "subjects": len(set(subjects)), "ifeval": len(ife), "tools": len(tools)}
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
