---
license: apache-2.0
base_model: mistralai/Ministral-3-8B-Instruct-2512-BF16
tags: [information-extraction, grounded-extraction, halo-competition, halo]
---

# Ministral 3 8B groundex

Made for the **White Circle Halo Competition** (`ft-mistral` track) and trained with **Halo** 1.3.0 (White Circle's
post-training framework) from `mistralai/Ministral-3-8B-Instruct-2512-BF16`. Writeup: `<writeup URL>`.

A specialist model for document extraction that runs locally: given a document and a list of fields (name, type,
description), it replies with one JSON object in which every value comes with the passage of the document it was
taken from, and fields the document does not state are `null`.

## Use

Prompt format: `groundex/prompt.py` in `<fork URL>` (the system prompt and the user message the model was trained on).
Serve with vLLM: `vllm serve <this repo> --max-model-len 16384 --config-format hf --load-format hf --tokenizer-mode hf`.

## Training

| Stage | Method | Data | Config | Hardware |
|---|---|---|---|---|
| 1 | SFT, LoRA (r 32, language-model projections), merged | `<dataset repo>` | `groundex/configs/` | |

## Evaluation

`bash groundex/scripts/eval.sh --model <repo> --seed <n>` (greedy). Strict field F1 counts a field only when the value
is right and its evidence is copied verbatim from the place the document states it.

| Model | Strict F1 | Value F1 | Hallucination rate | JSON valid |
|---|---|---|---|---|
| base | | | | |
| this model | | | | |

General skills (our check: GSM8K, MMLU, IFEval, BFCL simple): `<base vs this model>`.

## Limitations

Trained on synthetic documents; English; documents up to about 16k tokens. Not a replacement for review where errors
matter: the evidence spans are there so a person can check each value quickly.
