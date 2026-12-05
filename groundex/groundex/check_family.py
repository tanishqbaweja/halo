"""Check one document family before it is registered: `python -m groundex.check_family groundex.families.receipt`.

Builds train and eval items from that family alone and fails loudly if any invariant breaks: every stated value
has an anchor that spells its surface, gold evidence is valid, the reference answer scores perfectly, train and eval
layouts are disjoint, and the generator is deterministic. Prints statistics and one sample of each layout.
"""

from __future__ import annotations

import argparse
import collections
import importlib
import sys

from .core import MAX_EVIDENCE_CHARS
from .generate import generate, make_item
from .prompt import gold_answer
from .score import evidence_ok, score_item


def check(module_name: str, n: int, show: bool) -> int:
    fam = importlib.import_module(module_name).FAMILY
    fams = (fam,)
    names_seen: dict[str, str] = {}
    for f in fam.fields:
        for name in f.names:
            if name in names_seen:
                raise AssertionError(f"field name {name!r} used by both {names_seen[name]} and {f.key}")
            names_seen[name] = f.key
    splits = ["eval"] if fam.eval_only else ["train", "eval"]
    layouts: dict[str, set[str]] = {}
    for split in splits:
        items = generate(split, 1, n, families=fams)
        assert make_item(split, 1, 3, fams) == make_item(split, 1, 3, fams), "not deterministic"
        for it in items:
            for name, g in it["gold"].items():
                if g is None:
                    continue
                for s, e in g["anchors"]:
                    assert it["document"][s:e] == g["surface"], (it["id"], name)
                assert len(g["evidence"]) <= MAX_EVIDENCE_CHARS or "\n" in g["surface"], (it["id"], name)
                assert evidence_ok(g["evidence"], it["document"], g["anchors"]), (it["id"], name)
            r = score_item(it, gold_answer(it))
            assert r["exact"] and r["keys_ok"], it["id"]
        layouts[split] = {it["skin"] for it in items}
        lens = sorted(len(it["document"]) for it in items)
        nulls = sum(v is None for it in items for v in it["gold"].values())
        total = sum(len(it["gold"]) for it in items)
        asked = collections.Counter(f["key"] for it in items for f in it["fields"])
        print(
            f"{split}: {len(items)} items, layouts {sorted(layouts[split])}, chars median {lens[len(lens) // 2]} "
            f"max {lens[-1]}, null share {nulls / total:.2f}"
        )
        never = [f.key for f in fam.fields if f.key not in asked]
        if never:
            print(f"  WARNING: never requested: {never}")
        if show:
            for skin in sorted(layouts[split]):
                it = next(i for i in items if i["skin"] == skin)
                print(f"\n===== {split} / {skin} / {it['id']}\n{it['document']}\n--- {gold_answer(it)}\n")
    if not fam.eval_only:
        overlap = layouts["train"] & layouts["eval"]
        assert not overlap, f"layouts used in both splits: {overlap}"
    print("OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("module", help="e.g. groundex.families.receipt")
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--show", action="store_true", help="print one sample document per layout")
    args = ap.parse_args(argv)
    return check(args.module, args.n, args.show)


if __name__ == "__main__":
    sys.exit(main())
