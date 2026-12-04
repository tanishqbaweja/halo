"""General rows that keep the base model's general behaviour: its own answers to public general prompts.

The system message is the model's default system prompt (shipped in its Hub repo as SYSTEM_PROMPT.txt), filled with a
fixed date, so a row renders the same on any day; the chat template would otherwise insert today's date.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

FIXED_TODAY, FIXED_YESTERDAY = "2026-12-05", "2026-12-04"
_PROMPT_FILE = Path(__file__).with_name("data") / "ministral3_default_system_prompt.txt"


def default_system_prompt() -> str:
    text = _PROMPT_FILE.read_text(encoding="utf-8")
    return text.replace("{today}", FIXED_TODAY).replace("{yesterday}", FIXED_YESTERDAY)


def prompt_messages(prompt: str) -> list[dict[str, str]]:
    return [{"role": "system", "content": default_system_prompt()}, {"role": "user", "content": prompt}]


def general_row(p: dict[str, Any], answer: str, model: str) -> dict[str, Any]:
    return {"id": p["id"], "source": f"{p['source']} prompt, answer by {model}", "license": p["license"],
            "messages": prompt_messages(p["prompt"]) + [{"role": "assistant", "content": answer}]}
