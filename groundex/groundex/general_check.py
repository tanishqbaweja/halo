"""Our stand-in for the judges' general check: instruction following, knowledge, math and tool use.

    python -m groundex.general_check --base-url http://127.0.0.1:8000/v1 --data data/general_check --out out_dir

Run on the base model and on ours with the same settings (greedy, the model's default system prompt with a fixed date)
to see whether fine-tuning moved any of the four. IFEval is scored with lm-eval's checker (pip install lm-eval
langdetect immutabledict nltk); without it that suite is skipped. Tool use needs vLLM's tool parser
(`--enable-auto-tool-choice --tool-call-parser mistral`).
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .client import ChatClient
from .general import default_system_prompt

_NUM = re.compile(r"-?\$?\d[\d,]*\.?\d*")


GENERIC_SYSTEM_PROMPT = "You are a helpful assistant."
_SYSTEM = {"which": "default"}  # set by run(): default (the model's own, fixed date), generic, or none


def _msgs(user: str) -> list[dict[str, str]]:
    which = _SYSTEM["which"]
    if which == "none":
        return [{"role": "user", "content": user}]
    system = GENERIC_SYSTEM_PROMPT if which == "generic" else default_system_prompt()
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _to_float(s: str) -> float | None:
    try:
        return float(s.replace("$", "").replace(",", "").rstrip("."))
    except ValueError:
        return None


# ---------- math ----------


def gsm8k_request(x: dict) -> dict:
    return {
        "messages": _msgs(
            x["question"] + "\n\nSolve it step by step, then give the final answer on the last "
            "line as: Answer: <number>"
        )
    }


def gsm8k_score(x: dict, reply: dict) -> float:
    text = reply["text"]
    m = re.findall(r"Answer:\s*\**\s*(-?\$?\d[\d,]*\.?\d*)", text)
    cand = m[-1] if m else (_NUM.findall(text) or [""])[-1]
    v, g = _to_float(cand), _to_float(x["answer"])
    return float(v is not None and g is not None and abs(v - g) < 1e-6)


# ---------- knowledge ----------


def mmlu_request(x: dict) -> dict:
    opts = "\n".join(f"{L}. {c}" for L, c in zip("ABCD", x["choices"], strict=True))
    return {"messages": _msgs(f"{x['question']}\n\n{opts}\n\nReply with the letter of the correct option only.")}


def mmlu_score(x: dict, reply: dict) -> float:
    m = re.search(r"\b([ABCD])\b", reply["text"])
    return float(bool(m) and m.group(1) == x["answer"])


# ---------- instruction following ----------


def ifeval_request(x: dict) -> dict:
    return {"messages": _msgs(x["prompt"])}


def ifeval_score(x: dict, reply: dict) -> float:
    # lm-eval is optional (installed only where IFEval is scored); the caller catches the ImportError
    from lm_eval.tasks.ifeval.utils import process_results  # type: ignore  # noqa: PLC0415

    return float(process_results(x, [reply["text"]])["prompt_level_strict_acc"])


# ---------- tool use ----------

_TYPES = {"dict": "object", "float": "number", "tuple": "array", "any": "string"}


def _schema(s: Any) -> Any:
    if isinstance(s, dict):
        out = {k: _schema(v) for k, v in s.items() if k != "optional"}
        if isinstance(out.get("type"), str):
            out["type"] = _TYPES.get(out["type"], out["type"])
        return out
    if isinstance(s, list):
        return [_schema(v) for v in s]
    return s


def _tool_name(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", name)


def tools_request(x: dict) -> dict:
    tools = [
        {
            "type": "function",
            "function": {
                "name": _tool_name(f["name"]),
                "description": f.get("description", ""),
                "parameters": _schema(f["parameters"]),
            },
        }
        for f in x["function"]
    ]
    user = x["question"][0][-1]["content"]
    return {"messages": _msgs(user), "tools": tools, "tool_choice": "auto"}


def _same(pred: Any, allowed: list) -> bool:
    for a in allowed:
        if a == "" and pred in (None, ""):
            return True
        if isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(pred, (int, float, str)):
            try:
                if abs(float(pred) - float(a)) < 1e-6:
                    return True
            except ValueError:
                pass
        elif isinstance(a, str) and isinstance(pred, str):
            if a.strip().casefold() == pred.strip().casefold():
                return True
        elif pred == a:
            return True
    return False


def tools_score(x: dict, reply: dict) -> float:
    calls = reply.get("tool_calls") or []
    if len(calls) != 1:
        return 0.0
    fn = calls[0].get("function", {})
    ((gt_name, gt_args),) = x["ground_truth"][0].items()
    if fn.get("name") != _tool_name(gt_name):
        return 0.0
    try:
        args = json.loads(fn.get("arguments") or "{}")
    except json.JSONDecodeError:
        return 0.0
    if set(args) - set(gt_args):
        return 0.0
    return float(all(_same(args.get(k), allowed) for k, allowed in gt_args.items()))


SUITES: dict[str, tuple[Callable[[dict], dict], Callable[[dict, dict], float]]] = {
    "gsm8k": (gsm8k_request, gsm8k_score),
    "mmlu": (mmlu_request, mmlu_score),
    "ifeval": (ifeval_request, ifeval_score),
    "tools": (tools_request, tools_score),
}


def _complete(client: ChatClient, model: str, req: dict, max_tokens: int) -> dict:
    """Like ChatClient.complete, but keeps tool calls."""
    body = {"model": model, "temperature": 0.0, "max_tokens": max_tokens, "seed": 0, **req}
    r = urllib.request.Request(
        client.url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(r, timeout=client.timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    msg = data["choices"][0]["message"]
    return {
        "text": msg.get("content") or "",
        "tool_calls": msg.get("tool_calls") or [],
        "finish_reason": data["choices"][0].get("finish_reason"),
    }


def run(
    base_url: str,
    model: str,
    data_dir: str,
    suites: list[str],
    out_dir: str,
    workers: int = 32,
    system: str = "default",
) -> dict:
    if system not in ("default", "generic", "none"):
        raise ValueError(f"unknown system prompt choice: {system}")
    _SYSTEM["which"] = system
    client = ChatClient(base_url, None, timeout=600.0)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {}
    for name in suites:
        make, score = SUITES[name]
        xs = [
            json.loads(line)
            for line in (Path(data_dir) / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        max_tokens = 1024 if name in ("gsm8k", "ifeval") else 256
        with cf.ThreadPoolExecutor(workers) as pool:
            replies = list(
                pool.map(lambda x, make=make, max_tokens=max_tokens: _complete(client, model, make(x), max_tokens), xs)
            )
        try:
            scores: list[float | None] = [score(x, r) for x, r in zip(xs, replies, strict=True)]
        except ImportError:  # IFEval's checker lives in lm-eval; score_saved() scores the replies elsewhere
            scores = [None] * len(xs)
        (out / f"{name}.jsonl").write_text(
            "".join(
                json.dumps({"id": x["id"], "score": s, **r}) + "\n"
                for x, s, r in zip(xs, scores, replies, strict=True)
            ),
            encoding="utf-8",
        )
        report[name] = (
            {"n": len(xs), "accuracy": round(sum(scores) / len(scores), 4)}  # type: ignore[arg-type]
            if scores and scores[0] is not None
            else {"n": len(xs), "accuracy": None, "unscored": True}
        )
    (out / "general_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def score_saved(data_dir: str, replies_path: str) -> dict:
    """Score saved IFEval replies (where lm-eval is installed): prompt-level strict accuracy."""
    xs = {
        json.loads(x)["id"]: json.loads(x)
        for x in Path(data_dir, "ifeval.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    }
    rows = [json.loads(x) for x in Path(replies_path).read_text(encoding="utf-8").splitlines() if x.strip()]
    scores = [ifeval_score(xs[r["id"]], r) for r in rows]
    return {"n": len(scores), "accuracy": round(sum(scores) / len(scores), 4)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base-url", default="http://127.0.0.1:8000/v1")
    ap.add_argument("--model", default="model")
    ap.add_argument("--data", required=True)
    ap.add_argument("--suites", default="gsm8k,mmlu,ifeval,tools")
    ap.add_argument("--out", required=True)
    ap.add_argument("--system", default="default", choices=["default", "generic", "none"])
    args = ap.parse_args(argv)
    report = run(args.base_url, args.model, args.data, args.suites.split(","), args.out, system=args.system)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
