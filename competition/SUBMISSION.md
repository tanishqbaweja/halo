# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-mistral
- Model: mistralai/Ministral-3-8B-Instruct-2512-BF16
- Best-use tracks: modal, nebius, openrouter, firecrawl, white-circle
- Team lead: @tanishqbaweja
- Branch of the public fork that holds the final code: work

## What changed and why

A Halo SFT LoRA (merged into the weights) teaches Ministral 3 8B grounded extraction: given a document and a list of fields, it
replies with one JSON object in which each value carries a verbatim quote of where the document states it, and a field
the document does not state is `null`. Every answer can be checked against its quote, and an 8B model is meant to run on
one's own hardware, so private documents can stay on the machine (not yet measured off an H100). The training data come from a seeded generator with gold answers by
construction (10 document families, eval-only layouts and two eval-only families), LLM rewrites kept only when every
value survives verbatim, and the base model's own answers to general prompts. All code is in `groundex/`; Halo itself
is unchanged. A study with Halo's offline GRPO shows a label-free citation reward teaching the model to fill unstated
fields from related lines, and a White Circle policy term that judges only contested fills preventing it.

## Result

Document exact match (every requested field right: value, verbatim evidence covering where the document states it,
`null` when absent), as a fraction of documents: base model 0.543, ours 0.927, the mean over eval seeds 1, 2 and 3
(500 generated items each). Conditions: one H100, vLLM 0.32.0, greedy decoding, at most 2,048 output tokens, max
model length 16,384; training seed 42.

- Document exact, eval seeds 1 / 2 / 3: 0.506 / 0.614 / 0.508 (base) and 0.920 / 0.934 / 0.926 (ours)
- Strict field F1, eval seeds 1 / 2 / 3: 0.9193 / 0.9318 / 0.9254 (base) and 0.9935 / 0.9939 / 0.9938 (ours)
- Eval seed 4, run after the model was chosen (never used for a decision): document exact 0.510 -> 0.932, strict
  field F1 0.9229 -> 0.9932
- 22 real public documents: strict field F1 0.6392 -> 0.8822, document exact 0.1818 -> 0.4545; post-hoc
  (2026-12-07, `results/secondary.json`): value F1 0.8797 -> 0.9293, documents with every value right 0.3182 ->
  0.6364, strict F1 with table markup ignored in the evidence check 0.7766 -> 0.8822
- Eval seeds 1-4 by family (post-hoc): the 8 training families 0.5662 -> 0.9527 document exact (answers for absent
  fields 0.0365 -> 0.0015); the 2 eval-only families 0.413 -> 0.8333 (0.0516 -> 0.0435)
- General check: GSM8K 0.930 -> 0.910, MMLU 0.713 -> 0.702, IFEval 0.573 -> 0.593, BFCL simple 0.920 -> 0.915

## How to reproduce

```bash
bash groundex/scripts/eval.sh --model trebell/ministral3-8b-groundex --seed 1 --n 500
```

One H100, about 4.6 minutes from an empty cache (measured 2026-12-07 with this exact command; outputs go
to ${TMPDIR:-/tmp}/groundex-eval, outside the repository). `--seed` picks the eval items: seeds 1, 2 and 3 are the reported
runs (seed 1 was the development set; seeds 2 and 3 were first used for the final comparison), seed 4 was run once
after the model was chosen, and any other seed generates fresh items.
`--model mistralai/Ministral-3-8B-Instruct-2512-BF16` scores the base.
Training: `halo launch sft groundex/configs/sft-ministral3-8b-lora-final.yaml -n 1 --output_dir=<dir>
--report_to=none` (seed 42; the full dataset is `trebell/groundex-data`).

## What it builds on

Halo (whitecircle/halo) and its Ministral 3 example configs; vLLM; UltraChat 200k prompts (HuggingFaceH4, MIT) and
GSM8K (openai, MIT) for the general rows; MMLU, IFEval and BFCL items and lm-evaluation-harness (IFEval scoring) for our
general check. Data generated with openai/gpt-oss-120b, Qwen/Qwen3.8-27B and deepseek-ai/DeepSeek-V4.1-Flash-1017
(Nebius Token Factory) and ministral-8b-2512 (Mistral's API).

## Limits

English documents from the generator's 10 families plus 22 real public documents (US federal specimens); results on
real documents rest on those 22 (labels drafted and reviewed by Claude Opus 5.5 agents, no person), frontier models
are still ahead on whole-document exactness there, and Mistral Large 3 is more accurate on values. Eval items of the
training families reuse the training field wording. Evidence must
be a verbatim quote, so a value the document restates differently is judged against the places labelled in the eval.
The largest general-check drop is GSM8K (0.930 -> 0.910). Offline GRPO did not beat the SFT model on every eval set,
so it is reported as a study, and its penalty rewards were fragile: one training seed of the White Circle arm ended
with broken replies.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @tanishqbaweja, 2026-12-04
