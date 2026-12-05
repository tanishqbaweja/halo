"""Sample k replies per item from a served model: the raw material of offline GRPO.

    python -m groundex.sample --items train.jsonl --base-url http://127.0.0.1:8000/v1 --model model \
        --k 8 --temperature 1.0 --out samples.jsonl

Each output line is {"id", "completions": [text or null], "finish": [reason]}: one request per item asks for all k
replies at once (the server shares the prompt's cache), seeded per item (vLLM is not batch-invariant, so a rerun is
close to, not exactly, the same). A reply cut at max_tokens, or empty, is kept as null: not a reply to reward or train
on (the chat template refuses an empty assistant turn).
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
from typing import Any

from .client import ChatClient
from .prompt import messages


def sample_items(
    client: ChatClient,
    items: list[dict[str, Any]],
    model: str,
    k: int,
    temperature: float,
    top_p: float,
    max_tokens: int,
    seed: int,
    workers: int = 32,
) -> list[dict[str, Any]]:
    def one(i: int, item: dict[str, Any]) -> dict[str, Any]:
        # vLLM seeds the k children of one request seed, seed+1, ...: space items k apart, keyed by the item itself
        # (not its position in this call), so no two items share a stream and a split run seeds an item the same way
        choices = client.complete_n(
            messages(item),
            model,
            n=k,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            seed=seed * 1_000_003 + item.get("index", i) * k,
        )
        return {
            "id": item["id"],
            "completions": [
                c["text"] if c["finish_reason"] == "stop" and c["text"].strip() else None for c in choices
            ],
            "finish": [c["finish_reason"] for c in choices],
        }

    out: list[dict[str, Any] | None] = [None] * len(items)
    with cf.ThreadPoolExecutor(workers) as pool:
        futs = {pool.submit(one, i, it): i for i, it in enumerate(items)}
        for fut in cf.as_completed(futs):
            out[futs[fut]] = fut.result()
    return [s for s in out if s is not None]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--top-p", type=float, default=1.0)
    ap.add_argument("--max-tokens", type=int, default=2048)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    with open(args.items, encoding="utf-8") as fh:
        items = [json.loads(line) for line in fh if line.strip()]
    client = ChatClient(args.base_url, None, timeout=900.0)
    samples = sample_items(
        client, items, args.model, args.k, args.temperature, args.top_p, args.max_tokens, args.seed, args.workers
    )
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.writelines(json.dumps(s, ensure_ascii=False) + "\n" for s in samples)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
