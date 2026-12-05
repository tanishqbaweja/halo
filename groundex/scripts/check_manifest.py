"""Check competition/submission.yaml against the template on Halo's competition branch, as AGENTS.md asks:
it parses, holds exactly the template's keys (own names only inside `extra`), and every value keeps the template's
type (numbers unquoted, lists as lists, `extra` values quoted strings).

    python scripts/check_manifest.py <repo root>
"""

from __future__ import annotations

import subprocess
import sys

import yaml


def walk(tpl, cur, path, problems):
    if isinstance(tpl, dict):
        if not isinstance(cur, dict):
            problems.append(f"{path}: expected a mapping")
            return
        if path == "extra":
            for k, v in cur.items():
                if not isinstance(v, str):
                    problems.append(f"extra.{k}: must be a quoted string")
            return
        for k in tpl:
            if k not in cur:
                problems.append(f"{path}.{k}: missing")
        for k in cur:
            if k not in tpl:
                problems.append(f"{path}.{k}: not in the template")
        for k in tpl:
            if k in cur:
                walk(tpl[k], cur[k], f"{path}.{k}" if path else k, problems)
        return
    if tpl is None or cur is None:
        return  # the template leaves these empty; a filled value is checked by the judges' reading
    if isinstance(tpl, bool) != isinstance(cur, bool) or (
        isinstance(tpl, (int, float)) and not isinstance(cur, (int, float))
    ):
        problems.append(f"{path}: type {type(cur).__name__}, template has {type(tpl).__name__}")
    elif isinstance(tpl, str) and not isinstance(cur, str):
        problems.append(f"{path}: type {type(cur).__name__}, template has str")
    elif isinstance(tpl, list) and not isinstance(cur, list):
        problems.append(f"{path}: must be a list")


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    subprocess.run(["git", "-C", root, "fetch", "-q", "halo", "competition"], check=True)
    tpl = yaml.safe_load(
        subprocess.run(
            ["git", "-C", root, "show", "FETCH_HEAD:competition/submission.yaml"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        ).stdout
    )
    with open(f"{root}/competition/submission.yaml", encoding="utf-8") as fh:
        cur = yaml.safe_load(fh)
    problems: list[str] = []
    walk(tpl, cur, "", problems)
    for p in problems:
        print("PROBLEM:", p)
    print("manifest OK" if not problems else f"{len(problems)} problem(s)")
    print(f"track={cur.get('track')!r} extra={cur.get('extra')!r} final_review={cur.get('final_review')!r}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
