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

One Halo SFT stage (LoRA r32, merged) teaches Ministral 3 8B grounded extraction: for a document and a field list it
returns one JSON object where every value carries a verbatim quote of where the document states it, and an unstated
field is `null`. Training data: a seeded generator with gold answers by construction (10 document families, eval-only
layouts and two eval-only families), LLM rewrites kept only when every value survives verbatim, and the base model's
own answers to general prompts (`groundex/scripts/rebuild_sft.py` rebuilds the file byte for byte). All code is in
`groundex/`; Halo is unchanged. An offline-GRPO study shows a label-free citation reward teaching the model to fill
unstated fields, a White Circle policy term on contested fills preventing it, and a code-only control preventing it
too but leaving more stated fields empty.

## Result

Document exact match (every requested field right: value, verbatim evidence covering where the document states it,
`null` when absent), fraction of documents: base 0.543, ours 0.927, the mean over eval seeds 1-3 (500 generated items
each). One H100, vLLM 0.32.0, greedy decoding, at most 2,048 output tokens, max model length 16,384; training seed 42.

- Seeds 1 / 2 / 3: 0.506 / 0.614 / 0.508 -> 0.920 / 0.934 / 0.926; strict field F1 0.9193 / 0.9318 / 0.9254 ->
  0.9935 / 0.9939 / 0.9938. Never used for a decision: seed 4 0.510 -> 0.932, 5 0.524 -> 0.926, 6 0.528 -> 0.932.
- run.command rerun from scratch (seed 42, Halo image): 0.924 / 0.93 / 0.914 on seeds 1-3. Training seed 7 instead:
  0.904 / 0.928 / 0.918, and 0.94 on seed 4.
- Seed 4 baselines: the base with 3 worked examples 0.624, with schema-constrained decoding 0.550; Ministral 3 14B
  0.634. Reworded field names and descriptions: 0.526 -> 0.902.
- 22 real public documents: 0.1818 -> 0.4545, strict field F1 0.6392 -> 0.8822, value F1 0.8797 -> 0.9293
  (post-hoc); reworded fields 0.1818 -> 0.2727; the three baselines 0.0909, 0.2273, 0.1364.
- 14 new public documents (168 fields, judged blind by two sub-agents, 7 documents each): fields right 0.7202 -> 0.9702.
- General check, 1,319 GSM8K / 1,100 MMLU / 541 IFEval / 400 BFCL items: 0.9409 / 0.71 / 0.5767 / 0.8625 -> 0.9363 /
  0.71 / 0.597 / 0.87 (default system prompt); generic prompt: largest drop IFEval 0.6137 -> 0.6081. vLLM's mistral
  tokenizer mode could not serve this checkpoint (base or ours), so it is not reported.
- Every base-vs-model point measured is in the manifest's `points`.

## How to reproduce

```bash
bash groundex/scripts/train.sh                                                          # run.command
bash groundex/scripts/eval.sh --model trebell/ministral3-8b-groundex --seed 1 --n 500   # finetune.eval_command
```

- `train.sh`: the submitted recipe (`groundex/configs/sft-ministral3-8b-lora-final.yaml`, seed 42, reading
  `trebell/groundex-data:sft@train`), then the adapter merge; 51.0 minutes on one H100 in the public Halo
  image; outputs in `${TMPDIR:-/tmp}/groundex-train` (score `.../merged` with `eval.sh`).
- `eval.sh`: serves the model with vLLM 0.32.0 and scores it; 4.6 minutes on one H100 from an empty cache (measured in a
  CUDA 13.0.2 image with pip-installed vLLM, not Halo's vLLM image); outputs in `${TMPDIR:-/tmp}/groundex-eval`. Own
  server: `vllm serve <model> --served-model-name model --max-model-len 16384 --config-format hf --load-format hf
  --tokenizer-mode hf` and `VLLM_SERVER_URL=http://<host>:<port>/v1`.
- `--seed` picks the items (1-3 reported, 4-6 later checks, others fresh); `--model
  mistralai/Ministral-3-8B-Instruct-2512-BF16` scores the base. Live demo:
  https://huggingface.co/spaces/trebell/groundex-demo (sleeps when idle; waking takes a few minutes).

## What it builds on

Halo (whitecircle/halo) and its Ministral 3 example configs; vLLM; UltraChat 200k prompts (HuggingFaceH4, MIT) and
GSM8K (openai, MIT) for the general rows; MMLU, IFEval and BFCL items and lm-evaluation-harness (IFEval scoring) for
our general check. Data generated with openai/gpt-oss-120b, Qwen/Qwen3.8-27B and
deepseek-ai/DeepSeek-V4.1-Flash-1017 (Nebius Token Factory) and ministral-8b-2512 (Mistral's API).

## Limits

- English documents only. Real-document results rest on 22 US federal specimens labelled by Claude Opus 5.5 agents and
  checked by no person; the 14 new documents have blind verdicts, no labels. Besides seeds 2 and 3, the real set and
  the 4,000-item probe helped choose this model over SFT v2.
- On real documents Mistral Large 3 is more accurate on values, and part of the gain depends on familiar field wording.
  Leaving unstated fields empty did not carry over to the two families never trained on.
- A first, smaller general check showed GSM8K 0.930 -> 0.910; the larger rerun above shows 0.9409 -> 0.9363.
- Offline GRPO is a study: one seed of each penalty arm ended with broken replies.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @tanishqbaweja, 2026-12-04
