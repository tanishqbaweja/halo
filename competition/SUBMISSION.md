# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-mistral
- Model: mistralai/Ministral-3-8B-Instruct-2512-BF16
- Best-use tracks: modal, nebius, openrouter, firecrawl, white-circle, lovable
- Team lead: @tanishqbaweja
- Branch of the public fork that holds the final code: work

## What changed and why

One Halo SFT stage (a merged LoRA) teaches Ministral 3 8B grounded extraction: for a document and a field list it
returns one JSON object where every value carries a verbatim quote of where the document states it, and an unstated
field is `null`. Training data: generated documents with gold answers by construction, LLM rewrites kept only when
every value survives verbatim, and the base model's own answers to general prompts. All code is in `groundex/`; Halo
is unchanged. An offline-GRPO side study (not in the released model) uses White Circle's policies as a reward term
and to monitor its training checkpoints.

## Result

Document exact match (every requested field right: value, verbatim evidence, `null` when absent), fraction of
documents: base 0.543, ours 0.927, mean of eval seeds 1-3 (500 generated items each); greedy, at most 2,048 output
tokens, max model length 16,384, vLLM 0.32.0, one H100.

- Seeds 1 / 2 / 3: 0.506 / 0.614 / 0.508 -> 0.920 / 0.934 / 0.926; never used for a decision, seeds 4 / 5 / 6: 0.510 /
  0.524 / 0.528 -> 0.932 / 0.926 / 0.932. Retrained with run.command: 0.924 / 0.93 / 0.914 and 0.926 / 0.934 / 0.918.
- Seed 4 baselines: 3 worked examples 0.624, schema-constrained decoding 0.550, Ministral 3 14B 0.634; reworded field
  names 0.526 -> 0.902.
- SROIE (ICDAR 2019 organisers' labels; 712 receipt images, 626 distinct): value F1 0.8558 -> 0.9123 (0.8884 for a
  retrain with training seed 7), every value right 0.559 -> 0.7065. The open extractor NuExtract 2.0 8B (values only) gets 0.7458 (0.7348 against 0.7029 on
  distinct receipts, within noise) but trails on seed 4 and the real set (0.5, 0.1818 against 0.95, 0.6364).
- 22 real public documents: 0.1818 -> 0.4545. General check (GSM8K, MMLU, IFEval, BFCL; two system prompts): largest
  drop IFEval 0.6137 -> 0.6081.
- Data ablations (registered: removing a component matters if a metric moves past the training-seed spread with an
  interval excluding 0): without the 907 general rows, tool calls break (BFCL simple 0.87 -> 0.0375) and SROIE every
  value right falls to 0.632 (value F1 to 0.887, within the seed spread on the 626 distinct receipts); without the 841
  rewrites no registered metric passes.
- Checking the quotes instead of the documents (registered): on the 22 real documents 0.9184 of answered fields pass
  a label-free quote check (base 0.7021), but on SROIE it sends only 5 of 243 wrong values to review.
- Real applications (no labels, registered): on 27 more public documents of mostly new kinds, picked from Firecrawl
  search results and scraped with Firecrawl, three open judges on Nebius Token Factory, blind to which model wrote which reply, find 0.8978 of
  groundex's fields fully right against 0.7276 for the base model (post hoc, counting every field of a reply that
  does not parse as wrong: 0.7988 against 0.6997; groundex's replies to three SEC Form 4 filings do not parse); nearly
  all of the difference is verbatim quotes, and one judge's call on one document gave no verdict. The same judges agree with our earlier verdicts on the first 14 documents
  for 331 of 336 field verdicts.

## How to reproduce

```bash
bash groundex/scripts/train.sh                                                          # run.command
bash groundex/scripts/eval.sh --model trebell/ministral3-8b-groundex --seed 1 --n 500   # finetune.eval_command
```

`train.sh` trains the submitted recipe (seed 42, data from `trebell/groundex-data`) and merges it: 52.0 minutes on
one H100 in the public Halo image from empty caches. `eval.sh` serves the model with vLLM and scores it: 4.6 minutes
per seed from an empty cache. Live demo: https://huggingface.co/spaces/trebell/groundex-demo. Interactive showcase, built
with Lovable from the results files: https://groundex-results-atlas.lovable.app (its Quote check page runs `groundex/quote_check.py` in the browser on any model's reply, and its Try it page runs groundex on a Modal L4 endpoint, with the demo Space as a fallback, and fetches a public page or PDF with Firecrawl, both through Lovable Cloud server routes). Against ten API models through OpenRouter, groundex scores higher than any of the eight API models run on seed 4 (from its own document generator; within noise of DeepSeek-V4.1-Flash), while five score higher on the 22 real documents (`results/api_references.json`). On 41 more public documents labelled where two model families agree, groundex's lead is within noise (0.7215 -> 0.7743 fields fully right): ahead on the 14 earlier documents (0.6994 -> 0.9387), behind, within noise, on the 27 newer ones (0.7331 -> 0.6881; `results/extra_labels.json`). In a registered replay of saved replies, groundex used as a first pass keeps most documents local: sending each document its quote check flags whole to DeepSeek-V4.1-Flash gives 16 of 22 specimen forms (9 sent), as many as sending all 22 (interval -0.18 to 0.18), and 0.950 on seed 4 (14 of 500 sent; groundex 0.932, DeepSeek 0.902); the registered rule, swapping only the flagged fields, gives 14 of 22 and 0.952 (`results/cascade.json`). White Circle's policies as a second router did not help: its API sees every document, the gain with DeepSeek on the forms is within noise (18 against 16 of 22, interval 0.0 to 0.227), and with most other API models and on seed 4 it is below the quote check alone (`results/wc_router.json`).

## What it builds on

Halo and its Ministral 3 configs; vLLM; UltraChat 200k and GSM8K (MIT) for general rows; MMLU, IFEval, BFCL and
lm-evaluation-harness for the general check; SROIE (Voxel51/scanned_receipts, CC-BY-4.0); NuExtract 2.0 8B (MIT).
Data generated with gpt-oss-120b, Qwen3.8-27B, DeepSeek-V4.1-Flash (Nebius Token Factory) and ministral-8b-2512
(Mistral's API). Real-applications judges: DeepSeek-V4-Pro, GLM-5.4 and Kimi-K3.1-Pro (Nebius Token Factory).

## Limits

- English only. The 22 real documents were labelled by Claude agents, checked by no person (a blind second labelling
  by Gemini 3.1 Pro agreed on 220 of 224 fields), and helped choose this
  model (with the mean over seeds 1 to 3, the 4,000-item probe and the general check as a guard).
- Mistral Large 3 is more accurate on real-document values; part of the gain depends on familiar field wording;
  leaving unstated fields empty did not carry over to the two families never trained on.
- A first, smaller general check showed GSM8K 0.930 -> 0.910 (larger check: 0.9409 -> 0.9363).

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @tanishqbaweja, 2026-12-04
