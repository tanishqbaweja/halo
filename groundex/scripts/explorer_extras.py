"""Build the remaining data files behind the results explorer (built with Lovable), from files in this repository and
the published dataset: explorer/training.json, explorer/dataset.json and explorer/platforms.json.

    python scripts/explorer_extras.py --train <groundex-data/sft/train.jsonl> --real-published <real/items.jsonl> \
        --real-items <items-v2.jsonl> --rewrites-kept <rewrites-v1-kept.jsonl> --rewrites-raw <rewrites-v1-raw.jsonl> \
        --rewrite-src <items sent for rewriting> --out-dir explorer

- training.json: the released model's SFT loss and held-out loss per logging step, parsed from its Halo log
  (results/runs/20261205-sft-v3/log/train.log), with the run's summary line.
- dataset.json: the training rows by source and document family; three document rewrites made on Nebius Token
  Factory (one per model) next to the generated document each one rewrote, with the stated values to highlight; one
  training row per family; the 22 real evaluation documents with their sources and each model's field outcomes
  (groundex.score on the saved replies behind the reported numbers); the label audit's disagreements.
- platforms.json: the writeup's "Platforms used" table (parsed from writeup/full.html) and the Modal inventory
  (results/modal_usage.json).
"""

from __future__ import annotations

import argparse
import ast
import collections
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from groundex.score import score_item  # noqa: E402
from groundex.secondary import load_rows  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "results" / "runs"
SFT_LOG = RUNS / "20261205-sft-v3" / "log" / "train.log"
REAL_REPLIES = {
    "base": RUNS / "20261205-eval-real" / "replies-base.jsonl",
    "groundex": RUNS / "20261205-eval-b3-sftv3" / "sftv3" / "replies-real-v2.jsonl",
}
RECORD = re.compile(r"\{'(?:loss|eval_loss|train_runtime)'[^{}]*\}")


def jsonl(path: str | Path) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def num(x: Any) -> Any:
    try:
        return float(x)
    except (TypeError, ValueError):
        return x


def training(log: Path) -> dict[str, Any]:
    text = log.read_text(encoding="utf-8", errors="ignore")
    steps_per_epoch = int(re.search(r"Num update steps per epoch = (\d+)", text).group(1))
    train, held_out, summary = [], [], {}
    for m in RECORD.finditer(text):
        rec = {k: num(v) for k, v in ast.literal_eval(m.group(0)).items()}
        if "loss" in rec:
            train.append(
                {
                    "step": round(rec["epoch"] * steps_per_epoch),
                    "epoch": rec["epoch"],
                    "loss": rec["loss"],
                    "mean_token_accuracy": rec.get("mean_token_accuracy"),
                    "learning_rate": rec.get("learning_rate"),
                }
            )
        elif "eval_loss" in rec:
            held_out.append(
                {"step": round(rec["epoch"] * steps_per_epoch), "epoch": rec["epoch"], "loss": rec["eval_loss"]}
            )
        else:
            summary = {
                "train_runtime_s": rec["train_runtime"],
                "train_loss": rec["train_loss"],
                "output_tokens_seen": rec["num_unmasked_output_tokens_seen"],
                "epochs": rec["epoch"],
            }
    return {
        "what": "SFT of the released model (Halo LoRA on Ministral 3 8B, H100 on Modal): loss per logging step on "
        "the training rows and on the held-out split",
        "source": str(log.relative_to(ROOT).as_posix()),
        "steps_per_epoch": steps_per_epoch,
        "train": train,
        "held_out": held_out,
        "summary": summary,
    }


def composition(train_rows: list[dict[str, Any]], kept: list[dict[str, Any]]) -> dict[str, Any]:
    groups: collections.Counter = collections.Counter()
    families: collections.Counter = collections.Counter()
    rewrite_ids = {k["id"] for k in kept}
    for r in train_rows:
        src = r["source"]
        if src.startswith("groundex/"):
            fam = src.split("/")[1]
            families[fam] += 1
            groups[
                "document rewrites (Nebius Token Factory)" if r["id"] in rewrite_ids else "generated documents"
            ] += 1
        elif "ultrachat" in src:
            groups["general chat (UltraChat prompts, answers by Ministral 8B)"] += 1
        elif "gsm8k" in src:
            groups["general maths (GSM8K prompts, answers by Ministral 8B)"] += 1
        else:
            groups["other"] += 1
    return {
        "rows": len(train_rows),
        "by_group": dict(groups.most_common()),
        "extraction_rows_by_family": dict(families.most_common()),
    }


def rewrite_pairs(kept: list[dict[str, Any]], raw: list[dict[str, Any]], src: list[dict[str, Any]]) -> dict:
    by_src = {s["id"]: s for s in src}
    per_model: dict[str, list] = collections.defaultdict(list)
    for k in kept:
        per_model[k["rewrite"]["model"]].append(k)
    pairs: list[dict[str, Any]] = []
    for model in sorted(per_model):
        for k in per_model[model]:
            s = by_src.get(k["rewrite"]["source_id"])
            if s is None or len(s["document"]) > 2200 or len(k["document"]) > 2600:
                continue
            if any(k["family"] == q["family"] or k["rewrite"]["style"] == q["style"] for q in pairs):
                continue  # one family and one style per pair, so the three pairs show different rewrites
            surfaces = sorted({g["surface"] for g in k["gold"].values() if g}, key=lambda v: (-len(v), v))
            if len(surfaces) < 5:
                continue
            pairs.append(
                {
                    "model": model,
                    "style": k["rewrite"]["style"],
                    "family": k["family"],
                    "source_id": s["id"],
                    "generated": s["document"],
                    "rewrite": k["document"],
                    "stated_values": surfaces,
                }
            )
            break

    def why(reason: str) -> str:
        if reason.startswith("lost value"):
            return "a stated value did not survive"
        if reason.startswith("invented numbers"):
            return "a number not in the original appeared"
        return {"ok": "kept", "truncated": "reply cut off at the length limit"}.get(reason, reason)

    reasons = collections.Counter(why(r["reason"]) for r in raw)
    sent = collections.Counter(r["model"] for r in raw)
    kept_n = collections.Counter(k["rewrite"]["model"] for k in kept)
    return {
        "what": "Generated training documents rewritten by open models on Nebius Token Factory; a rewrite is kept "
        "only if every stated value survives character for character and no new number appears",
        "sent": len(raw),
        "kept": len(kept),
        "by_model": {m: {"sent": sent[m], "kept": kept_n[m]} for m in sorted(sent)},
        "reasons": dict(reasons.most_common()),
        "pairs": pairs,
    }


def training_rows(train_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out, seen = [], set()
    for r in train_rows:
        if not r["source"].startswith("groundex/"):
            continue
        fam = r["source"].split("/")[1]
        user = next(m["content"] for m in r["messages"] if m["role"] == "user")
        target = next(m["content"] for m in r["messages"] if m["role"] == "assistant")
        if fam in seen or len(user) > 3800:
            continue
        seen.add(fam)
        out.append(
            {"id": r["id"], "family": fam, "layout": r["source"].split("/")[2], "prompt": user, "target": target}
        )
    return out


def real_documents(published: list[dict[str, Any]], items: dict[str, dict], audit: dict) -> dict[str, Any]:
    rep = {m: {r["id"]: r.get("text") or "" for r in load_rows(str(p))} for m, p in REAL_REPLIES.items()}
    docs = []
    for p in published:
        it = items[p["id"]]
        row = {
            "id": p["id"],
            "family": p["family"],
            "source_url": p.get("source_url"),
            "document_published": bool(p.get("document")),
            "characters": len(it["document"]),
            "fields": len(it["fields"]),
            "stated": sum(g is not None for g in it["gold"].values()),
        }
        for m in rep:
            s = score_item(it, rep[m][p["id"]])
            row[m] = {
                "document_exact": bool(s["exact"]),
                "outcomes": dict(collections.Counter(f["outcome"] for f in s["fields"])),
            }
        docs.append(row)
    return {
        "what": "The 22 real public documents (US federal specimen documents found and scraped with Firecrawl); "
        "outcomes from groundex.score on the saved replies behind the reported numbers",
        "documents": docs,
        "label_audit": {k: audit[k] for k in ("fields", "agree", "agreement_rate", "stated_kappa") if k in audit}
        | {"disagreements": audit.get("disagreements", [])},
    }


class _Table(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_section = False
        self.done = False
        self.rows: list[list[str]] = []
        self.cell: list[str] | None = None
        self.row: list[str] | None = None
        self.heading = ""
        self.in_h2 = False

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "h2":
            self.in_h2, self.heading = True, ""
        elif self.in_section and not self.done and tag == "tr":
            self.row = []
        elif self.row is not None and tag in ("td", "th"):
            self.cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "h2":
            self.in_h2 = False
            if self.in_section and self.rows:
                self.done = True
            self.in_section = self.heading.strip() == "Platforms used"
        elif tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(re.sub(r"\s+", " ", "".join(self.cell)).strip())
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if not self.done:
                self.rows.append(self.row)
            self.row = None
        elif tag == "table" and self.in_section and self.rows:
            self.done = True

    def handle_data(self, data: str) -> None:
        if self.in_h2:
            self.heading += data
        if self.cell is not None:
            self.cell.append(data)


def platforms(html_path: Path, modal_usage: dict) -> dict[str, Any]:
    t = _Table()
    t.feed(html_path.read_text(encoding="utf-8"))
    head, body = t.rows[0], t.rows[1:]
    return {
        "what": "How each platform was used, from the writeup's Platforms used table, and every Modal app run",
        "source": str(html_path.relative_to(ROOT).as_posix()),
        "columns": head,
        "rows": [dict(zip(head, r, strict=False)) for r in body],
        "modal": modal_usage,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for a in ("--train", "--real-published", "--real-items", "--rewrites-kept", "--rewrites-raw", "--rewrite-src"):
        ap.add_argument(a, required=True)
    ap.add_argument("--out-dir", default=str(ROOT / "explorer"))
    args = ap.parse_args()
    out = Path(args.out_dir)
    train_rows = jsonl(args.train)
    kept = jsonl(args.rewrites_kept)
    files = {
        "training.json": training(SFT_LOG),
        "dataset.json": {
            "composition": composition(train_rows, kept),
            "rewrites": rewrite_pairs(kept, jsonl(args.rewrites_raw), jsonl(args.rewrite_src)),
            "training_rows": training_rows(train_rows),
            "real_documents": real_documents(
                jsonl(args.real_published),
                {r["id"]: r for r in load_rows(args.real_items)},
                json.loads((ROOT / "results" / "label_audit.json").read_text("utf-8")),
            ),
        },
        "platforms.json": platforms(
            ROOT / "writeup" / "full.html", json.loads((ROOT / "results" / "modal_usage.json").read_text("utf-8"))
        ),
    }
    for name, data in files.items():
        data = {"source": f"Generated by groundex/scripts/explorer_extras.py ({name})"} | data
        (out / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(name, (out / name).stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
