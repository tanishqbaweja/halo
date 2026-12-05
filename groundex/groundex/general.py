"""General rows that keep the base model's general behaviour: its own answers to public general prompts.

The system message is the model's default system prompt (shipped in its Hub repo as SYSTEM_PROMPT.txt), filled with a
fixed date, so a row renders the same on any day; the chat template would otherwise insert today's date.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import sys
from pathlib import Path
from typing import Any

from .client import ChatClient, load_env

FIXED_TODAY, FIXED_YESTERDAY = "2026-12-05", "2026-12-04"
_PROMPT_FILE = Path(__file__).with_name("data") / "ministral3_default_system_prompt.txt"


def default_system_prompt() -> str:
    text = _PROMPT_FILE.read_text(encoding="utf-8")
    return text.replace("{today}", FIXED_TODAY).replace("{yesterday}", FIXED_YESTERDAY)


def prompt_messages(prompt: str) -> list[dict[str, str]]:
    return [{"role": "system", "content": default_system_prompt()}, {"role": "user", "content": prompt}]


def general_row(p: dict[str, Any], answer: str, model: str) -> dict[str, Any]:
    return {
        "id": p["id"],
        "source": f"{p['source']} prompt, answer by {model}",
        "license": p["license"],
        "messages": prompt_messages(p["prompt"]) + [{"role": "assistant", "content": answer}],
    }


def main(argv: list[str] | None = None) -> int:
    """Answer general prompts with the base model through any OpenAI-compatible endpoint; resumable.

    python -m groundex.general --prompts data/general_prompts.jsonl --out general.jsonl --model ministral-8b-2512
        --base-url https://api.mistral.ai/v1 --api-key-env MISTRAL_API_KEY --env-file ../../.env
        --seed-param random_seed [--limit 46]
    """
    ap = argparse.ArgumentParser(description="general rows: the base model's own answers")
    ap.add_argument("--prompts", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", default="", help="model name recorded in each row (default: --model)")
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--api-key-env", default="")
    ap.add_argument("--env-file", default="")
    ap.add_argument("--seed-param", default="seed", choices=["seed", "random_seed", "none"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--max-tokens", type=int, default=2048)
    args = ap.parse_args(argv)
    load_env(args.env_file)
    client = ChatClient(args.base_url, os.environ.get(args.api_key_env) if args.api_key_env else None)
    prompts = [json.loads(x) for x in Path(args.prompts).read_text(encoding="utf-8").splitlines() if x.strip()]
    prompts = prompts[: args.limit] if args.limit else prompts
    done = set()
    if Path(args.out).exists():
        done = {json.loads(x)["id"] for x in Path(args.out).read_text(encoding="utf-8").splitlines() if x.strip()}
    todo = [p for p in prompts if p["id"] not in done]
    params: dict[str, Any] = {"temperature": 0.15, "top_p": 1.0, "max_tokens": args.max_tokens}
    if args.seed_param != "none":
        params[args.seed_param] = 0
    kept = dropped = tok_in = tok_out = 0
    with open(args.out, "a", encoding="utf-8", newline="\n") as fh, cf.ThreadPoolExecutor(args.workers) as pool:
        futs = {pool.submit(client.complete, prompt_messages(p["prompt"]), args.model, **params): p for p in todo}
        for fut in cf.as_completed(futs):
            res = fut.result()
            tok_in += res["usage"].get("prompt_tokens", 0)
            tok_out += res["usage"].get("completion_tokens", 0)
            if res["finish_reason"] != "stop" or not res["text"].strip():
                dropped += 1
                continue
            kept += 1
            fh.write(
                json.dumps(general_row(futs[fut], res["text"].strip(), args.label or args.model), ensure_ascii=False)
                + "\n"
            )
    print(
        json.dumps(
            {
                "kept": kept,
                "dropped_truncated_or_empty": dropped,
                "already_done": len(done),
                "prompt_tokens": tok_in,
                "completion_tokens": tok_out,
            }
        ),
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
