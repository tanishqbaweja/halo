"""Check the Modal serving endpoint behind the showcase's Try it page (D42; modal_jobs/serve.py).

    GROUNDEX_SERVE_URL=... GROUNDEX_SERVE_KEY=... python scripts/serve_check.py --out results/runs/20261211-serve/direct-test.json

Needs curl. The key reaches curl on stdin, never on the command line or on disk, and neither the key nor the URL is
printed or written. Checks, in order: refusals that must not start GPU work (no key, a bad field line, a
prompt over the token limit, an unknown call id); three seed-4 documents with their full field lists (the first after
the endpoint has been idle, so normally a cold start), each reply's SHA-256 beside the H100 evaluation reply's; then a
request cancelled while it generates, followed by another request, whose reply must be its own (a cancel terminates
the GPU container, so nothing of the cancelled request can leak into the next).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from groundex.generate import generate  # noqa: E402
from groundex.score import score_item  # noqa: E402

H100 = HERE / "results/runs/20261205-eval-fresh-s4/sftv3/replies-55533f0b2453.jsonl"


def sha(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


class Endpoint:
    def __init__(self) -> None:
        self.url, self.key = os.environ["GROUNDEX_SERVE_URL"].rstrip("/"), os.environ["GROUNDEX_SERVE_KEY"]

    def call(self, method: str, path: str, body: dict | None = None, key: str | None = None) -> tuple[int, dict]:
        """The headers (with the key) go to curl on stdin, never on the command line or to disk; the body goes in a
        temporary file."""
        key = self.key if key is None else key
        headers = "Content-Type: application/json\n" + (f"x-groundex-key: {key}\n" if key else "")
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            json.dump(body or {}, fh)
            data_file = fh.name
        try:
            args = ["curl", "-s", "-m", "60", "-H", "@-", "-w", "\n%{http_code}", self.url + path]
            if method == "POST":
                args += ["--data-binary", f"@{data_file}"]
            r = subprocess.run(args, input=headers.encode(), capture_output=True, check=False)
        finally:
            os.unlink(data_file)
        text, _, code = r.stdout.decode("utf-8", "replace").rpartition("\n")
        try:
            data = json.loads(text) if text.strip() else {}
        except ValueError:
            data = {"raw": text[:200]}
        return (int(code) if code.strip().isdigit() else 0), data

    def start(self, document: str, fields: str) -> tuple[int, dict]:
        return self.call("POST", "/extract", {"document": document, "fields": fields})

    def wait(self, call_id: str, limit: float = 330) -> dict:
        t0 = time.time()
        while time.time() - t0 < limit:
            code, res = self.call("GET", f"/result/{call_id}")
            if code != 202:
                return {"status": code, **res}
            time.sleep(3)
        self.call("POST", f"/cancel/{call_id}")
        return {"status": "gave up"}


def field_lines(item: dict) -> str:
    def kind(f: dict) -> str:
        return f"enum[{'|'.join(f['options'])}]" if f["type"] == "enum" else f["type"]

    return "\n".join(f"{f['name']} ({kind(f)}): {f['description']}" for f in item["fields"])


def run_one(ep: Endpoint, item: dict, h100: dict[str, str]) -> dict:
    t0 = time.time()
    code, started = ep.start(item["document"], field_lines(item))
    if code != 202:
        return {"id": item["id"], "start_status": code, **started}
    res = ep.wait(started["call_id"])
    reply = res.pop("reply", "") or ""
    return {
        "id": item["id"],
        "seconds_request_to_result": round(time.time() - t0, 1),
        **res,
        "fully_right": score_item(item, reply)["exact"] if reply else None,
        "reply_sha256": sha(reply) if reply else None,
        "h100_eval_reply_sha256": sha(h100[item["id"]]),
        "identical_to_h100_eval": bool(reply) and sha(reply) == sha(h100[item["id"]]),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    ep = Endpoint()
    h100 = {r["id"]: r.get("text") or "" for r in map(json.loads, H100.read_text(encoding="utf-8").splitlines()) if r}
    items = generate("eval", 4, 6)
    log: dict = {
        "what": "checks of the Modal serving endpoint (modal_jobs/serve.py) by scripts/serve_check.py",
        "date_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
    }
    t0 = time.time()
    log["refusals"] = {
        "no_key": ep.call("POST", "/extract", {"document": "x", "fields": "a (string): b"}, key="")[0],
        "bad_field_line": ep.start("x", "not a field line")[0],
        "over_token_limit": ep.start("漢" * 29_000, "a (string): b")[0],
        "unknown_call_id": ep.call("GET", "/result/fc-unknown")[0],
        "seconds_for_all_four": None,
    }
    log["refusals"]["seconds_for_all_four"] = round(time.time() - t0, 1)
    log["documents"] = [run_one(ep, it, h100) for it in items[:3]]
    # cancel while generating, then the next request must get its own reply
    code, started = ep.start(items[3]["document"], field_lines(items[3]))
    cancelled = {"id": items[3]["id"], "start_status": code}
    if code == 202:
        time.sleep(8)  # the container is warm from the documents above, so generation has begun
        cancelled["cancel_status"] = ep.call("POST", f"/cancel/{started['call_id']}")[0]
    log["cancelled_while_generating"] = cancelled
    log["after_cancel"] = run_one(ep, items[4], h100)
    Path(args.out).write_text(json.dumps(log, indent=1), encoding="utf-8")
    print(json.dumps(log, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
