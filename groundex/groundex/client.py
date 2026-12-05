"""A small OpenAI-compatible chat client (vLLM, Mistral, Nebius, OpenRouter) on the standard library only."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


def load_env(path: str | os.PathLike[str] | None) -> None:
    """Read KEY=VALUE lines into os.environ without printing anything. Existing variables win."""
    if not path or not Path(path).is_file():
        return
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


class ChatClient:
    def __init__(self, base_url: str, api_key: str | None, timeout: float = 300.0, max_retries: int = 6):
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries

    def complete(self, messages: list[dict[str, str]], model: str, **params: Any) -> dict[str, Any]:
        """One chat completion. Returns {"text", "usage", "finish_reason"}; retries rate limits and 5xx."""
        data = self._post(messages, model, **params)
        choice = data["choices"][0]
        return {
            "text": choice["message"].get("content") or "",
            "usage": data.get("usage", {}),
            "finish_reason": choice.get("finish_reason"),
        }

    def complete_n(self, messages: list[dict[str, str]], model: str, n: int, **params: Any) -> list[dict[str, Any]]:
        """`n` completions of one prompt in one request (the server shares the prompt's cache): [{"text",
        "finish_reason"}] in choice order."""
        data = self._post(messages, model, n=n, **params)
        choices = sorted(data["choices"], key=lambda c: c.get("index", 0))
        return [{"text": c["message"].get("content") or "", "finish_reason": c.get("finish_reason")} for c in choices]

    def _post(self, messages: list[dict[str, str]], model: str, **params: Any) -> dict[str, Any]:
        body = json.dumps({"model": model, "messages": messages, **params}).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        delay = 2.0
        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(self.url, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                retryable = e.code in (408, 409, 425, 429) or e.code >= 500
                detail = e.read().decode("utf-8", "replace")[:300]
                if not retryable or attempt == self.max_retries:
                    raise RuntimeError(f"HTTP {e.code} from {self.url}: {detail}") from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if attempt == self.max_retries:
                    raise RuntimeError(f"request to {self.url} failed: {e}") from None
            time.sleep(delay)
            delay = min(delay * 2, 60.0)
        raise RuntimeError("unreachable")

    def models(self) -> list[str]:
        req = urllib.request.Request(
            self.url.rsplit("/chat/completions", 1)[0] + "/models",
            headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else {},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return sorted(m["id"] for m in data.get("data", []))
