"""The measured train-to-eval similarity maximum (results/EXPERIMENTS.md, 20261211-similarity and, on whole prompts,
20261211-prompt-similarity).

    python scripts/similarity_max.py --train <sft/train.jsonl> --set eval-s1=<items.jsonl> ... \
        [--generate eval-s5=eval:5:500 ...] --out results/similarity.json
    python scripts/similarity_max.py ... --unit user --unit prompt --out results/prompt_similarity.json

Units: document (the default: the document alone), user (the user message: instructions, field list and document, as
groundex.prompt.messages builds it for evaluation and as the training rows hold it) and prompt (the system and user
messages together).

Word 5-gram shingles (groundex.dedup.shingles) of every training document (the SFT rows whose prompt holds a
document; the general rows hold none) and every evaluation document. Exact Jaccard of each evaluation document against
each training document by a sparse matrix product (shared shingles / union), and containment: the share of an
evaluation document's shingles that occur in any training document. MinHash (groundex.dedup) only reports pairs
above its threshold; this reports the maximum itself.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.dedup import document_of, shingles  # noqa: E402
from groundex.generate import generate  # noqa: E402
from groundex.prompt import messages as prompt_messages  # noqa: E402

MARKER = 'Document:\n"""\n'


def jsonl(path: str) -> list[dict[str, Any]]:
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def unit_text(msgs: list[dict[str, str]], unit: str) -> str:
    """The user message, or the system and user messages joined, of a conversation."""
    parts = [m["content"] for m in msgs if m["role"] == "user" or (unit == "prompt" and m["role"] == "system")]
    return "\n".join(parts)


def train_documents(path: str, unit: str = "document") -> list[str]:
    docs = []
    for row in jsonl(path):
        user = next((m["content"] for m in row.get("messages", []) if m["role"] == "user"), "")
        if MARKER in user:
            docs.append(document_of(row) if unit == "document" else unit_text(row["messages"], unit))
    return docs


def item_text(item: dict[str, Any], unit: str) -> str:
    return document_of(item) if unit == "document" else unit_text(prompt_messages(item), unit)


def matrix(sets: list[set[int]], vocab: dict[int, int]) -> sparse.csr_matrix:
    rows, cols = [], []
    for i, sh in enumerate(sets):
        for h in sh:
            j = vocab.get(h)
            if j is not None:
                rows.append(i)
                cols.append(j)
    data = np.ones(len(rows), dtype=np.float32)
    return sparse.csr_matrix((data, (rows, cols)), shape=(len(sets), len(vocab)))


def set_stats(
    docs: list[tuple[str, str]], vocab: dict[int, int], t: sparse.csr_matrix, t_sizes: np.ndarray, high: bool
) -> dict[str, Any]:
    """The highest Jaccard of each text to any training text, and its containment in the training texts."""
    sh = [shingles(d) for _, d in docs]
    e = matrix(sh, vocab)
    sizes = np.array([len(x) for x in sh], dtype=np.float64)
    inter = (e @ t.T).toarray()
    union = sizes[:, None] + t_sizes[None, :] - inter
    jac = np.divide(inter, union, out=np.zeros_like(inter), where=union > 0)
    best = jac.max(axis=1)
    arg = jac.argmax(axis=1)
    contained = np.asarray(e.sum(axis=1)).ravel() / np.maximum(sizes, 1)
    i = int(best.argmax())
    out: dict[str, Any] = {
        "documents": len(docs),
        "max_jaccard": round(float(best.max()), 4),
        "p99_jaccard": round(float(np.percentile(best, 99)), 4),
        "mean_best_jaccard": round(float(best.mean()), 4),
        "documents_at_or_above_0_5": int((best >= 0.5).sum()),
    }
    if high:
        out["documents_at_or_above_0_8"] = int((best >= 0.8).sum())
    out["most_similar_pair"] = {"eval_id": docs[i][0], "train_index": int(arg[i]), "jaccard": round(float(best[i]), 4)}
    out["mean_containment"] = round(float(contained.mean()), 4)
    out["max_containment"] = round(float(contained.max()), 4)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--train", required=True)
    ap.add_argument("--set", action="append", default=[], help="name=items.jsonl (rows with a document)")
    ap.add_argument("--generate", action="append", default=[], help="name=split:seed:n from groundex.generate")
    ap.add_argument(
        "--unit", action="append", choices=["document", "user", "prompt"], help="repeatable; default document"
    )
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    units = args.unit or ["document"]

    items: dict[str, list[dict[str, Any]]] = {}
    for spec in args.set:
        name, path = spec.split("=", 1)
        items[name] = jsonl(path)
    for spec in args.generate:
        name, rest = spec.split("=", 1)
        split, seed, n = rest.split(":")
        items[name] = generate(split, int(seed), int(n))

    by_unit: dict[str, dict[str, Any]] = {}
    n_train = 0
    for unit in units:
        train = train_documents(args.train, unit)
        n_train = len(train)
        train_sh = [shingles(d) for d in train]
        vocab: dict[int, int] = {}
        for sh in train_sh:
            for h in sh:
                vocab.setdefault(h, len(vocab))
        t = matrix(train_sh, vocab)
        t_sizes = np.array([len(x) for x in train_sh], dtype=np.float64)
        res: dict[str, Any] = {}
        for name, rows in items.items():
            docs = [(r.get("id", str(k)), item_text(r, unit)) for k, r in enumerate(rows)]
            res[name] = set_stats(docs, vocab, t, t_sizes, high=unit != "document")
            print(unit, name, json.dumps(res[name]), flush=True)
        by_unit[unit] = res

    if units == ["document"]:
        out: dict[str, Any] = {
            "what": "the highest Jaccard similarity (word 5-gram shingles) of each evaluation document to any training "
            "document, computed exactly, and containment in the training documents (20261211-similarity)",
            "train_documents": n_train,
            "sets": by_unit["document"],
        }
    else:
        out = {
            "what": "the highest Jaccard similarity (word 5-gram shingles) of each evaluation prompt to any training "
            "prompt, computed exactly, and containment in the training prompts (20261211-prompt-similarity); user = "
            "the user message (instructions, field list and document), prompt = the system and user messages",
            "train_rows": n_train,
            "units": by_unit,
        }
    Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
