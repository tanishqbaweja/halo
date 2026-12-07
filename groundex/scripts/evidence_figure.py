"""The evidence figure (results/evidence.png): document exact on eval seed 4 and on the 22 real documents for the base
model as prompted (zero-shot, 3 worked examples, schema-constrained), Ministral 3 14B, groundex, both models on
reworded fields, and the frontier references. Every number is read from results/final.json, results/evidence.json and
results/secondary.json.

    python scripts/evidence_figure.py --out results/evidence.png
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from groundex.figures import evidence_figure  # noqa: E402

RES = Path(__file__).resolve().parent.parent / "results"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(RES / "evidence.png"))
    args = ap.parse_args()
    final = json.loads((RES / "final.json").read_text(encoding="utf-8"))
    ev = json.loads((RES / "evidence.json").read_text(encoding="utf-8"))["sessions"]
    sec = json.loads((RES / "secondary.json").read_text(encoding="utf-8"))["real"]["all"]["models"]

    def de(session: str, name: str) -> float | None:
        s = ev.get(session, {}).get("sets", {}).get(name)
        return None if s is None else s.get("doc_exact_rate")

    s4 = final["fresh_eval_seed_4"]
    gen = [
        ("base, zero-shot", "base", s4["base"]["doc_exact"]),
        ("base, 3 worked examples", "base", de("base-hf", "s4-3shot")),
        ("base, JSON-schema decoding", "base", de("base-hf", "s4-guided")),
        ("base, reworded fields", "base", de("base-renamed", "s4-renamed")),
        ("Ministral 3 14B, zero-shot", "other", de("ministral-14b", "s4")),
        ("groundex, reworded fields", "groundex", de("groundex-renamed", "s4-renamed")),
        ("groundex", "groundex", s4["sft_v3"]["doc_exact"]),
    ]
    real = [
        ("base, zero-shot", "base", sec["base"]["strict_doc_exact"]),
        ("base, 3 worked examples", "base", de("base-hf", "real-3shot")),
        ("base, JSON-schema decoding", "base", de("base-hf", "real-guided")),
        ("base, reworded fields", "base", de("base-renamed", "real-renamed")),
        ("Ministral 3 14B, zero-shot", "other", de("ministral-14b", "real")),
        ("groundex, reworded fields", "groundex", de("groundex-renamed", "real-renamed")),
        ("groundex", "groundex", sec["sft-v3"]["strict_doc_exact"]),
        ("Mistral Large 3", "other", sec["mistral-large-3"]["strict_doc_exact"]),
        ("Claude Sonnet 5.5", "other", sec["claude-sonnet-5.5"]["strict_doc_exact"]),
    ]
    panels = [
        ("Generated eval, seed 4 (500 documents)", [r for r in gen if r[2] is not None]),
        ("22 real public documents", [r for r in real if r[2] is not None]),
    ]
    numbers = evidence_figure(panels, Path(args.out))
    print(json.dumps(numbers, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
