# Small public data used by groundex

| File | What | Source | Licence | Rebuilt by |
|---|---|---|---|---|
| `general_prompts.jsonl` | 616 first user turns + 300 questions: prompts for the general rows (the base model answers them) | `HuggingFaceH4/ultrachat_200k` (test_sft), `openai/gsm8k` (main/train) | MIT, MIT | `scripts/fetch_general_prompts.py` |
| `general_check/gsm8k.jsonl` | 200 math word problems with answers | `openai/gsm8k` (main/test) | MIT | `scripts/fetch_general_check.py` |
| `general_check/mmlu.jsonl` | 275 multiple-choice questions, 5 per subject from 55 of the 57 subjects (two fetches failed) | `cais/mmlu` (test) | MIT | same |
| `general_check/ifeval.jsonl` | 541 instruction-following prompts | `google/IFEval` | Apache-2.0 | same |
| `general_check/tools.jsonl` | 200 single function-call items with accepted answers | BFCL v4 `simple_python` (gorilla) | Apache-2.0 | same |
| `general_check_large/` (2026-12-07) | the larger general check: 1,319 GSM8K test problems (all), 1,100 MMLU questions (20 per subject, 55 of the 57 subjects; two fetches failed), 541 IFEval prompts (all), 400 BFCL simple_python items (all); revisions pinned in `sources.json` | same sources | same | `scripts/fetch_general_check.py --large` |
| `baselines/shots-train-s7777.jsonl` (2026-12-07) | 3 train-split items (generator seed 7777) used as the worked examples of the 3-shot baseline | the generator | Apache-2.0 | picked by a rule fixed before scoring from `python -m groundex.generate --split train --seed 7777`: the 3 shortest documents of distinct families with an absent field (`results/EXPERIMENTS.md`, 20261207-evidence) |

The `general_check` sets are our stand-in for the judges' private general check; they are not training data.
