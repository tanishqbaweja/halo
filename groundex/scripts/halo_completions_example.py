"""An example file in Halo's GRPO completions format, for the showcase's Quote check (it reads such files).

    python scripts/halo_completions_example.py --items <real/items.jsonl of trebell/groundex-data> \
        --template <the released model's chat_template.jinja> --out explorer/halo-completions-example.parquet

Halo's GRPO trainers write <output_dir>/completions/completions_<step>.parquet with the columns step, prompt (the
chat-templated prompt text), completion, one column per reward and advantage
(halo/trainers/grpo/rollout/completions_logging.py). This file is NOT from a training run: it holds saved evaluation
replies to the specimen forms whose text is published, step 0 the base model's and step 1 groundex's, so that the
check shows two steps; the reward column is groundex's citation reward (groundex.rewards.citation) on each reply, and
advantage is left empty because no group was sampled.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from transformers.utils.chat_template_utils import _compile_jinja_template

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from groundex.prompt import messages  # noqa: E402
from groundex.rewards import citation  # noqa: E402
from groundex.score import score_item  # noqa: E402

REPLIES = {
    0: ROOT / "results" / "runs" / "20261205-eval-real" / "replies-base.jsonl",
    1: ROOT / "results" / "runs" / "20261205-eval-b3-sftv3" / "sftv3" / "replies-real-v2.jsonl",
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--items", required=True)
    ap.add_argument("--template", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    template = _compile_jinja_template(Path(a.template).read_text(encoding="utf-8"))
    items = [json.loads(x) for x in Path(a.items).read_text(encoding="utf-8").splitlines() if x.strip()]
    items = [it for it in items if (it.get("document") or "").strip()]  # the forms published as text
    rows, check = [], {}
    for step, path in REPLIES.items():
        replies = {
            r["id"]: r.get("text") or "" for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())
        }
        exact = 0
        for it in items:
            reply = replies[it["id"]]
            prompt = template.render(
                messages=messages(it), bos_token="<s>", eos_token="</s>", add_generation_prompt=True
            )
            rows.append(
                {
                    "step": step,
                    "prompt": prompt,
                    "completion": reply,
                    "citation": float(citation(it, reply)),
                    "advantage": None,
                }
            )
            exact += bool(score_item(it, reply)["exact"])
        check[step] = {"replies": len(items), "every_field_right": exact}
    frame = pd.DataFrame(rows)
    frame["advantage"] = frame["advantage"].astype("float64")
    frame.to_parquet(a.out, index=False)
    print(json.dumps({"rows": len(frame), "forms": len(items), "by_step": check}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
