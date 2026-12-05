"""Fetch general prompts for the regularisation rows from public Hub datasets (no token needed).

    python scripts/fetch_general_prompts.py --out data/general_prompts.jsonl

UltraChat 200k (MIT; first user turn of test_sft conversations) and GSM8K (MIT; train questions). The base model's own
answers are generated later, so these rows keep its general behaviour rather than teaching another model's style.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request

API = "https://datasets-server.huggingface.co/rows"


def rows(dataset: str, config: str, split: str, offset: int, length: int) -> list[dict]:
    q = urllib.parse.urlencode(
        {"dataset": dataset, "config": config, "split": split, "offset": offset, "length": length}
    )
    for attempt in range(5):
        try:
            with urllib.request.urlopen(f"{API}?{q}", timeout=60) as r:
                return [x["row"] for x in json.loads(r.read().decode("utf-8"))["rows"]]
        except OSError:
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"could not fetch {dataset} {split} @ {offset}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--ultrachat", type=int, default=700)
    ap.add_argument("--gsm8k", type=int, default=300)
    args = ap.parse_args()
    out = []
    offsets = [0, 2500, 5000, 7500, 10000, 12500, 15000, 17500, 20000]
    per = -(-args.ultrachat // len(offsets))
    for off in offsets:
        for r in rows("HuggingFaceH4/ultrachat_200k", "default", "test_sft", off, min(100, per)):
            first = next((m["content"] for m in r["messages"] if m["role"] == "user"), "").strip()
            if 20 <= len(first) <= 2000:
                out.append(
                    {
                        "id": f"ultrachat-test_sft-{r['prompt_id']}",
                        "source": "HuggingFaceH4/ultrachat_200k@test_sft",
                        "license": "MIT",
                        "prompt": first,
                    }
                )
    for off in range(0, args.gsm8k, 100):
        for i, r in enumerate(rows("openai/gsm8k", "main", "train", off, 100)):
            out.append(
                {
                    "id": f"gsm8k-train-{off + i}",
                    "source": "openai/gsm8k@main/train",
                    "license": "MIT",
                    "prompt": r["question"].strip(),
                }
            )
    with open(args.out, "w", encoding="utf-8") as fh:
        for x in out:
            fh.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(f"{len(out)} prompts -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
