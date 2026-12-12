"""Copy the showcase's whole source, as deployed, from its server-rendered /source/all page.

    curl -s https://groundex-results-atlas.lovable.app/source/all -o <saved page>
    python -I scripts/lovable_source_all.py <saved page> groundex/explorer/lovable-src

The page lists every file the app's Source page collects (Vite import.meta.glob over src/ and the root config files,
no .env file) as <pre data-path="..."> blocks. Each block's text is written to <out_dir>/<path>. Nothing on the page
is run. Key-shaped strings are refused (the run stops) so that nothing secret can be copied by mistake; the browser's
public database address and publishable key, which every visitor's browser receives, are replaced by placeholders.
"""

from __future__ import annotations

import html
import json
import os
import re
import sys

KEY_SHAPED = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bfc-[0-9a-f]{20,}"),
    re.compile(r"\bhf_[A-Za-z0-9]{30,}"),
    re.compile(r"\bwc(?:eu)?-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"\bsb_secret_[A-Za-z0-9_-]{10,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]
PUBLIC = [
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
        "<publishable key, as served to browsers>",
    ),
    (re.compile(r"\bsb_publishable_[A-Za-z0-9_-]{10,}"), "<publishable key, as served to browsers>"),
    (re.compile(r"https://[a-z0-9]{16,}\.supabase\.co"), "https://<project>.supabase.co"),
]


def main() -> int:
    page, out = sys.argv[1], sys.argv[2]
    with open(page, encoding="utf-8") as fh:
        text = fh.read()
    blocks = re.findall(r'<pre[^>]*\sdata-path="([^"]+)"[^>]*>(.*?)</pre>', text, re.S)
    if not blocks:
        sys.exit("no <pre data-path> blocks found")
    written, replaced = [], 0
    for raw_path, body in blocks:
        path = html.unescape(raw_path).lstrip("/")
        if ".." in path.split("/") or path.startswith(".env") or "/.env" in path:
            sys.exit(f"refused path: {path}")
        content = html.unescape(body)
        for pat in KEY_SHAPED:
            if pat.search(content):
                sys.exit(f"{path}: a key-shaped string; nothing written for it")
        for pat, rep in PUBLIC:
            content, n = pat.subn(rep, content)
            replaced += n
        dest = os.path.join(out, path)
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        with open(dest, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
        written.append(path)
    print(json.dumps({"files": len(written), "public_values_replaced": replaced}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
