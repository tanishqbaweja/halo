"""Create (or overwrite) a Modal secret from chosen keys of a .env file, printing key names only.

    python scripts/modal_secret_from_env.py --env ../../.env --name groundex-keys --keys HF_TOKEN WHITECIRCLE_API_KEY

The values go through a temporary JSON file that is deleted at once (the Modal CLI's --from-dotenv needs python-dotenv
in its own environment, --from-json does not); they never appear on a command line or in output.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--keys", nargs="+", required=True)
    args = ap.parse_args()
    values: dict[str, str] = {}
    with open(args.env, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip().strip('"').strip("'")
    missing = [k for k in args.keys if not values.get(k)]
    if missing:
        raise SystemExit(f"missing in {args.env}: {missing}")
    fd, path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({k: values[k] for k in args.keys}, fh)
        # The CLI prints a check mark; on a Windows pipe its default code page cannot encode it.
        proc = subprocess.run(
            ["modal", "secret", "create", args.name, "--from-json", path, "--force"],
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    finally:
        os.remove(path)
    if proc.returncode != 0:
        tail = re.sub(r"[A-Za-z0-9_-]{20,}", "<redacted>", (proc.stderr or proc.stdout or "")[-600:])
        raise SystemExit(f"modal secret create failed (exit {proc.returncode}): {tail}")
    print(f"secret {args.name} set with keys: {', '.join(args.keys)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
