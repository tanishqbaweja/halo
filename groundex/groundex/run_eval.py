"""Score a model on grounded extraction through any OpenAI-compatible endpoint.

    python -m groundex.run_eval --model <served name> --seed 0 --data eval.jsonl --base-url http://localhost:8000/v1

Without --data it generates the eval split (--gen-seed, --n). Replies are cached in --out, so a rerun with the same
model, seed and sampling settings only sends the items it has not finished. Prints the metrics as one JSON object.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from .client import ChatClient, load_env
from .generate import generate
from .prompt import messages
from .score import aggregate, score_item


def load_items(args: argparse.Namespace) -> list[dict[str, Any]]:
    if args.data:
        with open(args.data, encoding="utf-8") as fh:
            items = [json.loads(line) for line in fh if line.strip()]
    else:
        items = generate("eval", args.gen_seed, args.n)
    return items[: args.limit] if args.limit else items


def run(args: argparse.Namespace) -> dict[str, Any]:
    load_env(args.env_file)
    api_key = os.environ.get(args.api_key_env) if args.api_key_env else None
    base_url = args.base_url or os.environ.get("VLLM_SERVER_URL", "http://localhost:8000/v1")
    client = ChatClient(base_url, api_key, timeout=args.timeout)
    items = load_items(args)
    params: dict[str, Any] = {"temperature": args.temperature, "top_p": args.top_p, "max_tokens": args.max_tokens}
    if args.seed_param != "none":
        params[args.seed_param] = args.seed
    settings = {"model": args.model, "params": params}
    # the model behind the served name, so one --out folder never reuses another model's replies
    if getattr(args, "model_id", ""):
        settings["model_id"] = args.model_id
    tag = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()[:12]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_path = out_dir / f"replies-{tag}.jsonl"
    done: dict[str, dict[str, Any]] = {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                done[rec["id"]] = rec
    todo = [it for it in items if it["id"] not in done]
    t0 = time.time()
    with open(cache_path, "a", encoding="utf-8") as cache, cf.ThreadPoolExecutor(args.workers) as pool:
        futures = {pool.submit(client.complete, messages(it), args.model, **params): it for it in todo}
        for n, fut in enumerate(cf.as_completed(futures), start=1):
            it = futures[fut]
            try:
                res = fut.result()
            except RuntimeError as e:
                print(f"[error] {it['id']}: {e}", file=sys.stderr)
                continue
            rec = {"id": it["id"], **res}
            done[it["id"]] = rec
            cache.write(json.dumps(rec, ensure_ascii=False) + "\n")
            cache.flush()
            if n % 20 == 0:
                print(f"[{n}/{len(todo)}] {time.time() - t0:.0f}s", file=sys.stderr)
    scored = [score_item(it, done[it["id"]]["text"]) for it in items if it["id"] in done]
    metrics = aggregate(scored)
    usage = [done[it["id"]].get("usage", {}) for it in items if it["id"] in done]
    metrics.update(
        {
            "model": args.model,
            "seed": args.seed,
            "settings": settings,
            "missing_replies": len(items) - len(scored),
            "prompt_tokens": sum(u.get("prompt_tokens", 0) for u in usage),
            "completion_tokens": sum(u.get("completion_tokens", 0) for u in usage),
            "truncated": sum(
                1 for it in items if it["id"] in done and done[it["id"]].get("finish_reason") == "length"
            ),
        }
    )
    (out_dir / f"scored-{tag}.jsonl").write_text("".join(json.dumps(s) + "\n" for s in scored), encoding="utf-8")
    (out_dir / f"metrics-{tag}.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--model", required=True, help="model name as the endpoint serves it")
    ap.add_argument("--model-id", default="", help="the model behind --model (hub id or path); part of the cache key")
    ap.add_argument("--seed", type=int, default=0, help="sampling seed")
    ap.add_argument("--data", help="items JSONL; default: generate the eval split")
    ap.add_argument("--gen-seed", type=int, default=1, help="generator seed when --data is not given")
    ap.add_argument("--n", type=int, default=300, help="items to generate when --data is not given")
    ap.add_argument("--limit", type=int, default=0, help="score only the first N items")
    ap.add_argument("--base-url", default="", help="OpenAI-compatible base URL; default $VLLM_SERVER_URL")
    ap.add_argument("--api-key-env", default="", help="environment variable holding the API key, if any")
    ap.add_argument("--env-file", default="", help="optional KEY=VALUE file to load keys from")
    ap.add_argument(
        "--seed-param",
        default="seed",
        choices=["seed", "random_seed", "none"],
        help="name of the seed parameter the endpoint takes (Mistral's API: random_seed)",
    )
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--top-p", type=float, default=1.0)
    ap.add_argument("--max-tokens", type=int, default=2048)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--out", default="eval_out", help="directory for replies, per-item scores and metrics")
    args = ap.parse_args(argv)
    metrics = run(args)
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
