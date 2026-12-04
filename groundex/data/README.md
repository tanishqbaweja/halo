# Small public data used by groundex

| File | What | Source | Licence | Rebuilt by |
|---|---|---|---|---|
| `general_prompts.jsonl` | 616 first user turns + 300 questions: prompts for the general rows (the base model answers them) | `HuggingFaceH4/ultrachat_200k` (test_sft), `openai/gsm8k` (main/train) | MIT, MIT | `scripts/fetch_general_prompts.py` |
| `general_check/gsm8k.jsonl` | 200 math word problems with answers | `openai/gsm8k` (main/test) | MIT | `scripts/fetch_general_check.py` |
| `general_check/mmlu.jsonl` | 275 multiple-choice questions, 5 per subject | `cais/mmlu` (test) | MIT | same |
| `general_check/ifeval.jsonl` | 541 instruction-following prompts | `google/IFEval` | Apache-2.0 | same |
| `general_check/tools.jsonl` | 200 single function-call items with accepted answers | BFCL v4 `simple_python` (gorilla) | Apache-2.0 | same |

The `general_check` sets are our stand-in for the judges' private general check; they are not training data.
