"""White Circle on Modal, in the Halo 1.3.0 image: create the grounding policies, then score offline-GRPO rows with them.

    modal run modal_jobs/whitecircle_jobs.py::create --dry-run      # what would change, nothing written
    modal run modal_jobs/whitecircle_jobs.py::create                # policies from configs/whitecircle_policies.json
    modal run modal_jobs/whitecircle_jobs.py::run_score --rows /vol/wc/calib/rows.jsonl --out /vol/wc/calib/scored.jsonl \
        --terms value_support=1,field_match=2,unstated_field=4,missed_field=8
    modal run modal_jobs/whitecircle_jobs.py::run_score_detail --rows /vol/wc/monitor/rows.jsonl \
        --out /vol/wc/monitor/verdicts.jsonl       # one request per completion, each policy's verdict kept

`create` runs Halo's `create-whitecircle-policies`, which attaches the policies to the environment through its own
`halo-grpo` condition, and keeps the policy ids it prints on the Volume (/vol/wc/terms.json). `score` renders the
reward YAML from those ids and runs Halo's `score-offline-grpo` (each completion's reward = sum of weight x score over
the terms). With one policy per term and weights 1, 2, 4, 8 the reward encodes which policies passed; `--terms
grounding=1` makes one term listing every policy (one request per completion, as in training).

The API key and the environment id come from the Modal secret `groundex-whitecircle`; neither is written to the repo,
and the job prints neither.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

import modal

HALO_IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
STAGING = Path(__file__).resolve().parent.parent
FORK = STAGING.parent  # our checkout of the competition branch (the repo root)
POLICIES = "/root/configs/whitecircle_policies.json"
TERMS_FILE = Path("/vol/wc/terms.json")

app = modal.App("groundex-whitecircle")
volume = modal.Volume.from_name("groundex", create_if_missing=True, version=2)
image = (
    modal.Image.from_registry(HALO_IMAGE)
    .entrypoint([])
    .run_commands("pip install --upgrade 'typing_extensions>=4.14' 'aiohttp>=3.12' 'whitehalo==1.3.0'")
    # The competition branch's White Circle scorer (merged Dec 3, 22:53 UTC; in our base commit) paces Events against
    # the project's per-second limit and resends a rate-limited completion; the 1.3.0 image's own copy sends as fast as
    # replies come and drops every rate-limited check. So the branch's code is mounted over the image's at /workspace,
    # as the README says for branch-only changes, with the whitecircle 0.2.0 SDK its lock file names (its rate-limit
    # header lets the pacer read the limit instead of guessing it).
    .run_commands("pip install 'whitecircle==0.2.0'")
    .env({"PYTHONPATH": "/workspace", "HALO_IN_CONTAINER": "1", "HF_HOME": "/vol/hf", "TMPDIR": "/tmp"})
    .add_local_dir(FORK / "halo", "/workspace/halo", ignore=["__pycache__", "*.pyc"])
    .add_local_dir(FORK / "scripts", "/workspace/scripts", ignore=["__pycache__", "*.pyc"])
    .add_local_dir(STAGING / "configs", "/root/configs")
)
secret = modal.Secret.from_name("groundex-whitecircle")


def _redact(text: str) -> str:
    env = os.environ.get("WHITECIRCLE_ENVIRONMENT_ID", "")
    if env:
        text = text.replace(env, "<environment>")
    return re.sub(r"\b[A-Za-z0-9_-]{20,}\b", "<id>", text)


def _halo(args: list[str], log_path: Path | None = None) -> str:
    proc = subprocess.run(["halo", "run", *args], capture_output=True, text=True, cwd="/workspace")
    out = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(out, encoding="utf-8")
    if proc.returncode != 0:
        raise RuntimeError(f"halo run {args[0]} failed ({proc.returncode}):\n{_redact(out[-3000:])}")
    return out


def _parse_terms(printed: str) -> dict[str, list[str]]:
    """The `rewards:` block create-whitecircle-policies prints: each term's name and its policy ids."""
    terms: dict[str, list[str]] = {}
    name = None
    for line in printed.splitlines():
        m = re.match(r"\s*name:\s*(\S+)\s*$", line)
        if m:
            name = m.group(1)
            continue
        m = re.match(r"\s*(policies|checklist):\s*\[(.*)\]\s*$", line)
        if m and name:
            terms[name] = [x.strip() for x in m.group(2).split(",") if x.strip()]
            name = None
    return terms


@app.function(image=image, cpu=1.0, memory=2048, volumes={"/vol": volume}, secrets=[secret], timeout=900)
def create_policies(dry_run: bool = False) -> dict:
    from importlib.metadata import version

    env = os.environ["WHITECIRCLE_ENVIRONMENT_ID"]
    args = ["create-whitecircle-policies", "--environment-id", env, "--policies", POLICIES]
    if dry_run:
        args.append("--dry-run")
    out = _halo(args)
    result: dict = {"whitecircle": version("whitecircle"), "dry_run": dry_run}
    if dry_run:
        result["plan"] = _redact(out.strip())
        return result
    terms = _parse_terms(out)
    if not terms:
        raise RuntimeError("no rewards block in the output:\n" + _redact(out[-2000:]))
    TERMS_FILE.parent.mkdir(parents=True, exist_ok=True)
    TERMS_FILE.write_text(json.dumps(terms, indent=1), encoding="utf-8")
    volume.commit()
    result["terms"] = {k: len(v) for k, v in terms.items()}
    return result


def _rewards_yaml(spec: str, max_concurrency: int, max_retries: int) -> str:
    """`name=weight,...`: a term per policy set of terms.json, or `grounding=w` for one term over every policy."""
    known = json.loads(TERMS_FILE.read_text(encoding="utf-8"))
    env = os.environ["WHITECIRCLE_ENVIRONMENT_ID"]
    lines = ["rewards:"]
    for part in spec.split(","):
        name, weight = part.split("=")
        ids = [i for v in known.values() for i in v] if name == "grounding" else known[name]
        lines += [
            "  - source: whitecircle",
            f"    name: {name}",
            f"    weight: {float(weight)}",
            f"    environment_id: {env}",
            f"    policies: [{', '.join(ids)}]",
            f"    max_concurrency: {max_concurrency}",
            f"    max_retries: {max_retries}",
        ]
    return "\n".join(lines) + "\n"


def _score_once(spec: str, rows: str, out: str, max_concurrency: int, max_retries: int) -> None:
    cfg = Path("/tmp/wc_rewards.yaml")  # holds the environment id, so it stays in the container
    cfg.write_text(_rewards_yaml(spec, max_concurrency, max_retries), encoding="utf-8")
    log = Path(out).with_suffix(".log")
    try:
        _halo(["score-offline-grpo", str(cfg), "--input", rows, "--output", out], log_path=log)
    finally:
        if log.exists():
            log.write_text(_redact(log.read_text(encoding="utf-8")), encoding="utf-8")


def _key(row: dict, completion: list) -> str:
    return json.dumps([row["prompt"], completion], ensure_ascii=False, sort_keys=True)


def _score_sharded(terms: str, rows: str, out: str, max_concurrency: int, max_retries: int, shard_rows: int) -> None:
    """Halo's scorer rewrites its output from the start, so a long run goes in shards of `shard_rows` rows; a shard
    whose output already exists (from an earlier, interrupted call) is kept, not sent again."""
    with open(rows, encoding="utf-8") as fh:
        lines = [line for line in fh if line.strip()]
    parts = []
    for i in range(0, len(lines), shard_rows):
        stem = str(Path(out).with_suffix("")) + f".part{i // shard_rows:03d}"
        part_in, part_out = stem + ".in.jsonl", stem + ".jsonl"
        parts.append(part_out)
        if Path(part_out).exists() and Path(part_out).stat().st_size > 0:
            continue
        Path(part_in).write_text("".join(lines[i : i + shard_rows]), encoding="utf-8")
        _score_once(terms, part_in, part_out, max_concurrency, max_retries)
        volume.commit()
        time.sleep(2)
    with open(out, "w", encoding="utf-8") as fh:
        for p in parts:
            fh.write(Path(p).read_text(encoding="utf-8"))


@app.function(image=image, cpu=2.0, memory=4096, volumes={"/vol": volume}, secrets=[secret], timeout=3 * 3600)
def score(
    rows: str,
    out: str,
    terms: str,
    max_concurrency: int = 2,
    max_retries: int = 8,
    one_term_at_a_time: bool = False,
    shard_rows: int = 0,
) -> dict:
    """Score `rows` into `out`. With `one_term_at_a_time`, each term runs as its own Halo pass (out.<name>.jsonl) and
    the passes are summed per completion; a completion any pass dropped is dropped. Halo probes every term at start,
    and several probes at once can trip a 5-events-per-second project limit. With `shard_rows`, one term spec runs
    in resumable shards."""
    volume.reload()
    with open(rows, encoding="utf-8") as fh:
        inputs = [json.loads(line) for line in fh if line.strip()]
    t0 = time.time()
    try:
        if shard_rows > 0:
            _score_sharded(terms, rows, out, max_concurrency, max_retries, shard_rows)
        elif not one_term_at_a_time:
            _score_once(terms, rows, out, max_concurrency, max_retries)
        else:
            parts = [p.split("=") for p in terms.split(",")]
            found: list[tuple[float, dict[str, float]]] = []
            for i, (name, weight) in enumerate(parts):
                if i:
                    time.sleep(3)  # let the last pass's events leave the one-second window before the next probe
                part_out = str(Path(out).with_suffix("")) + f".{name}.jsonl"
                _score_once(f"{name}=1", rows, part_out, max_concurrency, max_retries)
                got = {}
                with open(part_out, encoding="utf-8") as part_fh:
                    for line in part_fh:
                        if line.strip():
                            r = json.loads(line)
                            for c, v in zip(r["completions"], r["rewards"], strict=True):
                                got[_key(r, c)] = v
                found.append((float(weight), got))
            with open(out, "w", encoding="utf-8") as fh:
                for r in inputs:
                    kept, rewards = [], []
                    for c in r["completions"]:
                        vals = [got.get(_key(r, c)) for _, got in found]
                        if all(v is not None for v in vals):
                            kept.append(c)
                            rewards.append(sum(w * v for (w, _), v in zip(found, vals, strict=True)))
                    if kept:
                        fh.write(json.dumps({**r, "completions": kept, "rewards": rewards}, ensure_ascii=False) + "\n")
    finally:
        volume.commit()
    with open(out, encoding="utf-8") as fh:
        kept = [json.loads(line) for line in fh if line.strip()]
    logs = sorted(Path(out).parent.glob(Path(out).stem + "*.log"))
    return {
        "rows_in": len(inputs),
        "completions_in": sum(len(r["completions"]) for r in inputs),
        "rows_out": len(kept),
        "completions_out": sum(len(r["completions"]) for r in kept),
        "seconds": round(time.time() - t0),
        "logs": [str(p) for p in logs],
        "log_tail": _redact(logs[-1].read_text(encoding="utf-8")[-800:]) if logs else "",
    }


@app.function(image=image, cpu=2.0, memory=4096, volumes={"/vol": volume}, secrets=[secret], timeout=3 * 3600)
def score_detail(rows: str, out: str, max_concurrency: int = 2, max_retries: int = 8, batch: int = 64) -> dict:
    """Every completion of `rows` checked once by one White Circle term listing every policy (one request per
    completion, as training sends it), keeping each policy's verdict, which Halo's offline scorer folds into one
    reward. Halo's own term parser and scorer do the checks; only the per-policy metrics are read off its results.
    Writes one line per completion to `out`: id, k (index in the row), score (share of policies not flagged),
    flags (policy name -> 1 if flagged) and the scorer's error, if any. Resumable: a completion already scored in
    `out` is not sent again (20261209-wc-monitor)."""
    import asyncio

    from halo.entrypoints.offline_reward_scoring import build_reward_functions
    from halo.rewards.samples import samples_from_completions

    volume.reload()
    with open(rows, encoding="utf-8") as fh:
        inputs = [json.loads(line) for line in fh if line.strip()]
    known = json.loads(TERMS_FILE.read_text(encoding="utf-8"))
    name_of = {pid: name for name, ids in known.items() for pid in ids}
    done: set[tuple[str, int]] = set()
    if Path(out).exists():
        for line in Path(out).read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if r.get("score") is not None:
                    done.add((r["id"], r["k"]))
    todo = [(row, k, c) for row in inputs for k, c in enumerate(row["completions"]) if (row["id"], k) not in done]
    cfg = Path("/tmp/wc_rewards.yaml")  # holds the environment id, so it stays in the container
    cfg.write_text(_rewards_yaml("grounding=1", max_concurrency, max_retries), encoding="utf-8")
    t0 = time.time()
    stats = {"completions_in": sum(len(r["completions"]) for r in inputs), "already_done": len(done), "sent": 0}
    stats["errors"] = 0

    async def _go() -> None:
        functions, _ = build_reward_functions(cfg, with_reference=False)
        scorer = functions[0].scorer
        await scorer.verify()
        try:
            with open(out, "a", encoding="utf-8") as fh:
                for i in range(0, len(todo), batch):
                    part = todo[i : i + batch]
                    samples = samples_from_completions([r["prompt"] for r, _, _ in part], [c for _, _, c in part])
                    results = await scorer.score(samples)
                    for (row, k, _), res in zip(part, results, strict=True):
                        flags = {}
                        for key, val in (res.metrics or {}).items():
                            leaf = key.rsplit("/", 1)[-1]
                            if leaf in name_of:
                                flags[name_of[leaf]] = int(val >= 0.5)
                        line = {"id": row["id"], "k": k, "score": res.score, "flags": flags}
                        if res.error:
                            line["error"] = _redact(res.error)[:300]
                            stats["errors"] += 1
                        fh.write(json.dumps(line, ensure_ascii=False) + "\n")
                    fh.flush()
                    stats["sent"] += len(part)
                    volume.commit()
        finally:
            await scorer.aclose()

    try:
        asyncio.run(_go())
    finally:
        volume.commit()
    stats["seconds"] = round(time.time() - t0)
    return stats


@app.function(image=image, cpu=1.0, memory=1024, secrets=[secret], timeout=300)
def usage_report(period: int = 30) -> dict:
    """The account's White Circle usage over the trailing `period` days (UTC), from the SDK's billing endpoint: event
    counts and cost by kind, in USD (the endpoint gives millionths). Prints no key or environment id."""
    from whitecircle import WhiteCircle

    client = WhiteCircle()
    rep = client.billing.usage(period=period).model_dump(by_alias=True, mode="json")

    def usd(x: dict) -> dict:
        return {"count": x["count"], "cost_usd": round(x["cost_micros"] / 1e6, 4)}

    kinds = ("message", "tool", "agent", "function", "reasoning")
    return {
        "from": rep["from"],
        "to": rep["to"],
        **{k: usd(rep[k]) for k in kinds},
        "total_usd": round(rep["total_micros"] / 1e6, 4),
    }


@app.local_entrypoint()
def usage(period: int = 30) -> None:
    print(json.dumps(usage_report.remote(period=period), indent=1))


@app.local_entrypoint()
def run_score_detail(rows: str, out: str, max_concurrency: int = 2, max_retries: int = 8) -> None:
    print(
        json.dumps(score_detail.remote(rows=rows, out=out, max_concurrency=max_concurrency, max_retries=max_retries))
    )


@app.local_entrypoint()
def create(dry_run: bool = False) -> None:
    print(json.dumps(create_policies.remote(dry_run=dry_run), indent=1))


@app.local_entrypoint()
def run_score(
    rows: str,
    out: str,
    terms: str,
    max_concurrency: int = 2,
    max_retries: int = 8,
    one_term_at_a_time: bool = False,
    shard_rows: int = 0,
) -> None:
    print(
        json.dumps(
            score.remote(
                rows=rows,
                out=out,
                terms=terms,
                max_concurrency=max_concurrency,
                max_retries=max_retries,
                one_term_at_a_time=one_term_at_a_time,
                shard_rows=shard_rows,
            ),
            indent=1,
        )
    )
