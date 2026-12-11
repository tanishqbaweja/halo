"""Extract the files the showcase's Source page embeds (Vite ?raw imports become template literals) from a saved
copy of its main bundle, without running any of it.

    python -I scripts/lovable_source_copy.py <saved index-*.js> <out_dir>
"""

import os
import re
import sys

with open(sys.argv[1], encoding="utf-8") as fh_in:
    src = fh_in.read()
out = sys.argv[2]
table = re.search(r"files:\[\{path:`src/routes/api/extract-modal-start\.ts`", src)
start = src.rfind("=[{id:`routes`", 0, table.end())
block = src[start : src.index("}]}]", start) + 4]
pairs = re.findall(r"\{path:`([^`]+)`,text:([A-Za-z_$][\w$]*)\}", block)


def literal(name: str) -> str:
    m = re.search(r"(?:^|[,;\s{(])" + re.escape(name) + r"=`", src)
    if not m:
        sys.exit(f"no template literal for {name}")
    i, buf = m.end(), []
    while True:
        c = src[i]
        if c == "\\":
            buf.append(src[i : i + 2])
            i += 2
            continue
        if c == "`":
            break
        if c == "$" and src[i + 1] == "{":
            sys.exit(f"{name}: an interpolation in a raw file")
        buf.append(c)
        i += 1
    raw = "".join(buf)
    esc = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}

    def un(m2: re.Match) -> str:
        s = m2.group(0)
        k = s[1]
        if k in esc:
            return esc[k]
        if k == "x":
            return chr(int(s[2:4], 16))
        if k == "u":
            return chr(int(s[3:-1], 16)) if s[2] == "{" else chr(int(s[2:6], 16))
        if k == "\n":
            return ""
        return k

    return re.sub(r"\\(u\{[0-9a-fA-F]+\}|u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|\n|.)", un, raw)


for path, var in pairs:
    text = literal(var)
    dest = os.path.join(out, path)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text if text.endswith("\n") else text + "\n")
    print(f"{path}: {len(text.splitlines())} lines")
