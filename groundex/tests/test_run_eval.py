"""End-to-end test of run_eval against a local mock OpenAI-compatible server (no model, no network)."""

from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from groundex.generate import generate
from groundex.prompt import gold_answer
from groundex.run_eval import run

ITEMS = generate("eval", 21, 12)
BY_USER = {}
for _it in ITEMS:
    from groundex.prompt import messages as _m

    BY_USER[_m(_it)[1]["content"]] = _it


def _handler(mode: str):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # keep test output quiet
            pass

        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            it = BY_USER[body["messages"][1]["content"]]
            if mode == "gold":
                text = gold_answer(it)
            elif mode == "nulls":
                text = json.dumps({f["name"]: None for f in it["fields"]})
            else:
                text = "I cannot help with that."
            out = {
                "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            }
            data = json.dumps(out).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return H


@pytest.mark.parametrize("mode", ["gold", "nulls", "refuse"])
def test_run_eval_end_to_end(tmp_path, mode):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(mode))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    data = tmp_path / "items.jsonl"
    data.write_text("".join(json.dumps(i) + "\n" for i in ITEMS), encoding="utf-8")
    args = argparse.Namespace(
        model="m",
        seed=0,
        data=str(data),
        gen_seed=1,
        n=0,
        limit=0,
        base_url=f"http://127.0.0.1:{server.server_address[1]}/v1",
        api_key_env="",
        env_file="",
        seed_param="seed",
        temperature=0.0,
        top_p=1.0,
        max_tokens=100,
        workers=4,
        timeout=30.0,
        out=str(tmp_path / "out"),
    )
    m = run(args)
    server.shutdown()
    assert m["items"] == 12 and m["missing_replies"] == 0
    if mode == "gold":
        assert m["strict_f1"] == 1.0 and m["doc_exact_rate"] == 1.0
    elif mode == "nulls":
        assert m["hallucination_rate"] == 0.0 and m["miss_rate"] == 1.0 and m["strict_f1"] == 0.0
    else:
        assert m["json_ok_rate"] == 0.0 and m["strict_f1"] == 0.0
    # a second run reads every reply from the cache
    again = run(args)
    assert again["strict_f1"] == m["strict_f1"]
