"""Measure cold and warm starts of modal_jobs/serve_snapcheck.py (deployed) against the published Try it endpoint's.

    <Modal client's python> scripts/serve_snapcheck.py --out results/runs/20261212-serve-snapshot/check-a10g.json

Run with the Python that has the Modal client (it calls the deployed class directly, no web front or key). Order:
`--starts` cold starts of the model container (each after an idle longer than its 2 s scale-down; Modal makes the
GPU snapshots during the first few), then the three seed-4 documents of scripts/serve_check.py, each after an idle,
so each is a cold start, then the same three back to back on the warm container. Every reply's SHA-256 is compared
with the H100 evaluation's reply for that document, and each reply is scored.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import modal  # noqa: E402

from groundex.generate import generate  # noqa: E402
from groundex.score import score_item  # noqa: E402

H100 = HERE / "results/runs/20261205-eval-fresh-s4/sftv3/replies-55533f0b2453.jsonl"
IDLE = 25  # seconds between calls meant to be cold: the container scales down after 2 idle seconds


def sha(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def field_lines(item: dict) -> str:
    def kind(f: dict) -> str:
        return f"enum[{'|'.join(f['options'])}]" if f["type"] == "enum" else f["type"]

    return "\n".join(f"{f['name']} ({kind(f)}): {f['description']}" for f in item["fields"])


def one(cls, item: dict, h100: dict[str, str]) -> dict:
    t0 = time.time()
    res = cls().extract.remote(item["document"], field_lines(item), t0)
    reply = res.pop("reply", "") or ""
    return {
        "id": item["id"],
        "seconds_request_to_result": round(time.time() - t0, 1),
        **res,
        "fully_right": score_item(item, reply)["exact"] if reply else None,
        "identical_to_h100_eval": bool(reply) and sha(reply) == sha(h100[item["id"]]),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--app", default="groundex-serve-snapcheck")
    ap.add_argument("--starts", type=int, default=5)
    args = ap.parse_args()
    cls = modal.Cls.from_name(args.app, "Groundex")
    h100 = {r["id"]: r.get("text") or "" for r in map(json.loads, H100.read_text(encoding="utf-8").splitlines()) if r}
    items = generate("eval", 4, 6)[:3]  # the documents scripts/serve_check.py used
    log: dict = {
        "what": "cold and warm starts of modal_jobs/serve_snapcheck.py by scripts/serve_snapcheck.py",
        "date_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
        "starts": [],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    for i in range(args.starts):
        t0 = time.time()
        info = cls().warm.remote(t0)
        log["starts"].append({"start": i + 1, "seconds_call_to_return": round(time.time() - t0, 1), **info})
        print(json.dumps(log["starts"][-1]), flush=True)
        out.write_text(json.dumps(log, indent=1), encoding="utf-8")
        time.sleep(IDLE)
    log["cold_documents"] = []
    for it in items:
        log["cold_documents"].append(one(cls, it, h100))
        print(json.dumps(log["cold_documents"][-1]), flush=True)
        out.write_text(json.dumps(log, indent=1), encoding="utf-8")
        time.sleep(IDLE)
    cls().warm.remote(time.time())  # bring a container up, then the warm runs follow at once
    log["warm_documents"] = [one(cls, it, h100) for it in items]
    for d in log["warm_documents"]:
        print(json.dumps(d), flush=True)
    out.write_text(json.dumps(log, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
