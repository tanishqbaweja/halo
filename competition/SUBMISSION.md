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

One Halo SFT stage (a merged LoRA) teaches Ministral 3 8B grounded extraction: for a document and a field list it
returns one JSON object where every value carries a verbatim quote of where the document states it, and an unstated
field is `null`. Training data: a seeded generator with gold answers by construction (eval-only layouts and two
eval-only families), LLM rewrites kept only when every value survives verbatim, and the base model's own answers to
general prompts. All code is in `groundex/`; Halo is unchanged. In an offline-GRPO study, a White Circle policy term
stops a label-free citation reward from teaching the model to fill unstated fields; a code-only control stops it too
but empties more stated fields.

## Result

Document exact match (every requested field right: value, verbatim evidence, `null` when absent), fraction of
documents: base 0.543, ours 0.927, mean of eval seeds 1-3 (500 generated items each); greedy, vLLM 0.32.0, one H100.

- Seeds 1 / 2 / 3: 0.506 / 0.614 / 0.508 -> 0.920 / 0.934 / 0.926; untouched seeds 4 / 5 / 6: 0.510 / 0.524 / 0.528
  -> 0.932 / 0.926 / 0.932. Retrained with run.command: 0.924 / 0.93 / 0.914 and 0.926 / 0.934 / 0.918.
- Seed 4 baselines: 3 worked examples 0.624, schema-constrained decoding 0.550, Ministral 3 14B 0.634; reworded field
  names 0.526 -> 0.902.
- SROIE, 712 receipts labelled by the ICDAR 2019 organisers: value F1 0.8558 -> 0.9123, receipts with every value
  right 0.559 -> 0.7065. NuExtract 2.0 8B, an open extractor scored on values, gets more receipts fully right (0.7458)
  but fewer documents on seed 4 and the real set (0.5 and 0.1818 against 0.95 and 0.6364).
- 22 real public documents: 0.1818 -> 0.4545 (reworded fields 0.1818 -> 0.2727); 14 more judged blind: fields right
  0.7202 -> 0.9702. General check (GSM8K, MMLU, IFEval, BFCL; two system prompts): largest drop IFEval 0.6137 -> 0.6081.
- The manifest's points hold every base-vs-model pair in `groundex/results/*.json`.

## How to reproduce

```bash
bash groundex/scripts/train.sh                                                          # run.command
bash groundex/scripts/eval.sh --model trebell/ministral3-8b-groundex --seed 1 --n 500   # finetune.eval_command
```

`train.sh` trains the submitted recipe (seed 42, data from `trebell/groundex-data`) and merges it: 52.0 minutes on
one H100 in the public Halo image from empty caches. `eval.sh` serves the model with vLLM and scores it: 4.6 minutes
per seed from an empty cache; in Halo's own vLLM image (entrypoint overridden) base 0.506 / 0.622 / 0.51 and ours
0.920 / 0.934 / 0.924. More in `groundex/README.md`; live demo: https://huggingface.co/spaces/trebell/groundex-demo.

## What it builds on

Halo (whitecircle/halo) and its Ministral 3 configs; vLLM; UltraChat 200k (HuggingFaceH4, MIT) and GSM8K (openai, MIT)
for general rows; MMLU, IFEval, BFCL and lm-evaluation-harness for the general check; SROIE (mirror
Voxel51/scanned_receipts, CC-BY-4.0); NuExtract 2.0 8B (numind, MIT). Data generated with openai/gpt-oss-120b,
Qwen/Qwen3.8-27B, deepseek-ai/DeepSeek-V4.1-Flash-1017 (Nebius Token Factory) and ministral-8b-2512 (Mistral's API).

## Limits

- English only. The 22 real documents were labelled by Claude agents, checked by no person; with seeds 2 and 3 and the
  4,000-item probe they helped choose this model.
- Mistral Large 3 is more accurate on real-document values; part of the gain depends on familiar field wording;
  leaving unstated fields empty did not carry over to the two families never trained on.
- A first, smaller general check showed GSM8K 0.930 -> 0.910 (larger check: 0.9409 -> 0.9363). Offline GRPO is a
  study: one seed of each penalty arm ended with broken replies.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @tanishqbaweja, 2026-12-04
