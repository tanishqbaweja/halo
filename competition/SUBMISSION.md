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

One Halo SFT stage (LoRA r32, merged) teaches Ministral 3 8B grounded extraction. Given a document and a list of
fields, the model replies with one JSON object in which each value carries a verbatim quote of where the document
states it, and a field the document does not state is `null`. The training data come from three sources: a seeded
generator with gold answers by construction (10 document families, eval-only layouts and two eval-only families);
LLM rewrites kept only when every value survives verbatim; and the base model's own answers to general prompts. The
training file is rebuilt byte for byte by `groundex/scripts/rebuild_sft.py`. All code is in `groundex/`; Halo itself
is unchanged. A study with Halo's offline GRPO shows two things: a label-free citation reward teaches the model to
fill unstated fields from related lines, and a White Circle policy term that judges contested fills prevents it.
A code-only control (the same penalty with no White Circle verdict) prevents it too, but leaves more stated fields
empty.

## Result

Document exact match (every requested field right: the value, verbatim evidence covering where the document states
it, and `null` when absent), as a fraction of documents: base model 0.543, ours 0.927. That is the mean over eval
seeds 1, 2 and 3, 500 generated items each. Conditions: one H100, vLLM 0.32.0, greedy decoding, at most 2,048 output
tokens, max model length 16,384; training seed 42.

- Eval seeds 1 / 2 / 3: 0.506 / 0.614 / 0.508 -> 0.920 / 0.934 / 0.926. Strict field F1 0.9193 / 0.9318 / 0.9254
  -> 0.9935 / 0.9939 / 0.9938.
- Seeds never used for a decision: seed 4 0.510 -> 0.932, seed 5 0.524 -> 0.926, seed 6 0.528 -> 0.932.
- The same recipe retrained with training seed 7 (not the released checkpoint): 0.904 / 0.928 / 0.918 on seeds
  1-3 (mean strict F1 0.9931), seed 4 0.94, real documents 0.3636.
- Baselines on seed 4: the base with 3 worked examples 0.624, with schema-constrained decoding 0.550; Ministral 3
  14B zero-shot 0.634. Reworded field names and descriptions: 0.526 -> 0.902.
- 22 real public documents:
  - document exact 0.1818 -> 0.4545, strict field F1 0.6392 -> 0.8822;
  - post-hoc (2026-12-07): value F1 0.8797 -> 0.9293, every value right 0.3182 -> 0.6364;
  - baselines: 3 worked examples 0.0909, schema-constrained 0.2273, Ministral 3 14B 0.1364;
  - reworded fields: 0.1818 -> 0.2727.
- 14 new public documents (168 fields, judged blind by two sub-agents): share of fields right 0.7202 -> 0.9702.
- General check on 1,319 GSM8K / 1,100 MMLU / 541 IFEval / 400 BFCL items, default system prompt: 0.9409 / 0.71 /
  0.5767 / 0.8625 -> 0.9363 / 0.71 / 0.597 / 0.87. Generic system prompt: in the manifest; its largest drop is IFEval,
  0.6137 -> 0.6081. vLLM's mistral tokenizer mode could not serve this checkpoint (every request was refused, for the
  base and for ours), so that variant is not reported.
- Every base-vs-model point measured is in the manifest's `points`.

## How to reproduce

```bash
bash groundex/scripts/eval.sh --model trebell/ministral3-8b-groundex --seed 1 --n 500
```

- One H100, 4.6 minutes from an empty cache. Outputs go to `${TMPDIR:-/tmp}/groundex-eval`, outside the repository.
- Try it: a live demo at https://huggingface.co/spaces/trebell/groundex-demo (one 24 GB GPU; it sleeps when idle and
  takes a few minutes to wake).
- `--seed` picks the eval items: seeds 1-3 are the reported runs and seeds 4-6 the later checks; any other seed
  generates fresh items. `--model mistralai/Ministral-3-8B-Instruct-2512-BF16` scores the base.
- Training: `halo launch sft groundex/configs/sft-ministral3-8b-lora-final.yaml -n 1 --output_dir=<dir>
  --report_to=none` (seed 42; it reads `trebell/groundex-data:sft@train`), then
  `halo run merge-peft-adapters --adapter_dir=<dir>/checkpoint-828 --output_dir=<merged>`.

## What it builds on

Halo (whitecircle/halo) and its Ministral 3 example configs; vLLM; UltraChat 200k prompts (HuggingFaceH4, MIT) and
GSM8K (openai, MIT) for the general rows; MMLU, IFEval and BFCL items and lm-evaluation-harness (IFEval scoring) for
our general check. Data generated with openai/gpt-oss-120b, Qwen/Qwen3.8-27B and
deepseek-ai/DeepSeek-V4.1-Flash-1017 (Nebius Token Factory) and ministral-8b-2512 (Mistral's API).

## Limits

- English documents only. The real-document results rest on 22 US federal specimens, with labels drafted and
  reviewed by Claude Opus 5.5 agents and checked by no person; the 14 new documents have no labels, only blind
  verdicts.
- On real documents Mistral Large 3 is more accurate on values, and part of the gain depends on familiar field
  wording.
- Leaving unstated fields empty did not carry over to the two families never trained on.
- The first, smaller general check showed a GSM8K drop of 0.930 -> 0.910; the larger rerun above shows 0.9409 ->
  0.9363.
- Offline GRPO is reported as a study; its penalty rewards were fragile.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @tanishqbaweja, 2026-12-04
