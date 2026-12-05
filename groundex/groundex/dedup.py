"""Train/eval overlap check: `python -m groundex.dedup --train sft.jsonl --eval eval.jsonl [fresh.jsonl ...]`.

Exact duplicates by hash of the whitespace-normalised document, near duplicates by MinHash over word 5-grams (128
permutations, banded LSH, candidates confirmed by exact Jaccard). Reports, per eval file, the highest Jaccard
similarity to any training document and how many eval documents reach the threshold.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Iterable

_TOKEN = re.compile(r"\w+", re.UNICODE)
_PRIME = (1 << 61) - 1
_PERMS = 128
_BANDS = 32  # 32 bands x 4 rows: pairs above ~0.6 Jaccard almost always become candidates


def _coeffs() -> list[tuple[int, int]]:
    out = []
    for i in range(_PERMS):
        h = hashlib.sha256(f"minhash-{i}".encode()).digest()
        out.append((int.from_bytes(h[:8], "big") % _PRIME or 1, int.from_bytes(h[8:16], "big") % _PRIME))
    return out


_COEFFS = _coeffs()


def shingles(text: str, n: int = 5) -> set[int]:
    toks = _TOKEN.findall(text.lower())
    if len(toks) < n:
        return {int.from_bytes(hashlib.blake2b(" ".join(toks).encode(), digest_size=8).digest(), "big")}
    return {
        int.from_bytes(hashlib.blake2b(" ".join(toks[i : i + n]).encode(), digest_size=8).digest(), "big")
        for i in range(len(toks) - n + 1)
    }


def signature(sh: set[int]) -> list[int]:
    return [min((a * x + b) % _PRIME for x in sh) for a, b in _COEFFS]


def jaccard(a: set[int], b: set[int]) -> float:
    return len(a & b) / len(a | b) if a or b else 1.0


def document_of(row: dict) -> str:
    """The document of an item row, or of an SFT row (taken from its user message)."""
    if "document" in row:
        return row["document"]
    user = next(m["content"] for m in row["messages"] if m["role"] == "user")
    start = user.find('Document:\n"""\n')
    return user[start + 14 :].rsplit('\n"""', 1)[0] if start != -1 else user


def load(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def check(train_rows: Iterable[dict], eval_sets: dict[str, list[dict]], threshold: float) -> dict:
    train_docs = [document_of(r) for r in train_rows if "document" in r or r.get("source", "").startswith("groundex")]
    exact = {hashlib.sha256(" ".join(d.split()).encode()).hexdigest() for d in train_docs}
    train_sh = [shingles(d) for d in train_docs]
    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    rows_per_band = _PERMS // _BANDS
    for i, sh in enumerate(train_sh):
        sig = signature(sh)
        for b in range(_BANDS):
            buckets[(b, hash(tuple(sig[b * rows_per_band : (b + 1) * rows_per_band])))].append(i)
    report = {"train_documents": len(train_docs), "threshold": threshold, "eval": {}}
    for name, rows in eval_sets.items():
        best_all, n_exact, n_near = 0.0, 0, 0
        # a published pointer row carries no text (groundex.real rebuild restores it): counted and reported, not checked
        texts = [d for d in map(document_of, rows) if d is not None]
        for d in texts:
            if hashlib.sha256(" ".join(d.split()).encode()).hexdigest() in exact:
                n_exact += 1
            sh = shingles(d)
            sig = signature(sh)
            cands = set()
            for b in range(_BANDS):
                cands.update(buckets.get((b, hash(tuple(sig[b * rows_per_band : (b + 1) * rows_per_band]))), ()))
            best = max((jaccard(sh, train_sh[i]) for i in cands), default=0.0)
            best_all = max(best_all, best)
            n_near += best >= threshold
        report["eval"][name] = {
            "documents": len(texts),
            "exact_duplicates": n_exact,
            f"near_duplicates_at_{threshold}": n_near,
            "max_jaccard_among_lsh_candidates": round(best_all, 4),
        }
        if len(texts) < len(rows):
            report["eval"][name]["rows_without_text"] = len(rows) - len(texts)
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--train", required=True, nargs="+")
    ap.add_argument("--eval", required=True, nargs="+")
    ap.add_argument("--threshold", type=float, default=0.8)
    args = ap.parse_args(argv)
    train = [r for p in args.train for r in load(p)]
    report = check(train, {p: load(p) for p in args.eval}, args.threshold)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
