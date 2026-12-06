---
license: apache-2.0
base_model: mistralai/Ministral-3-8B-Instruct-2512-BF16
language: [en]
tags: [information-extraction, grounded-extraction, json, halo, halo-competition]
---

# Ministral 3 8B, grounded extraction

Given a document and a list of fields (name, type, description), the model replies with one JSON object: each field
is `{"value": ..., "evidence": "..."}`, the evidence copied verbatim from the document, or `null` when the document
does not state the field. Every value can be checked against its quote, and a field the document leaves out stays
empty instead of being guessed.

Fine-tuned from `mistralai/Ministral-3-8B-Instruct-2512-BF16` with [Halo](https://github.com/whitecircle/halo)
1.3.0 (LoRA r32 on the language model's projections, merged) for White Circle's Halo Competition (track
`ft-mistral`). Code, training recipe and run logs: the [code repository](https://github.com/tanishqbaweja/halo/tree/work/groundex)
(`groundex/`).

## How to use

The prompt format is in `groundex/prompt.py` of the code repository (a system turn and one user turn with the
instructions, the field list and the document). Serve with vLLM:

```bash
vllm serve trebell/ministral3-8b-groundex --max-model-len 16384 --config-format hf --load-format hf --tokenizer-mode hf
```

## Results

| Set | Metric | Base | This model |
|---|---|---|---|
| Generated eval, generator seeds 1-3 x 500 items (eval-only layouts; 2 document families never trained on; seed 1 was the development set) | document exact (mean) | 0.543 | 0.927 |
| same | strict field F1 (mean) | 0.9255 | 0.9937 |
| same | answers for fields the document does not state | 2.7-5.1% | 0.3-1.4% |
| Generated eval, seed 4 (500 items, run after the model was chosen: never used for a decision) | document exact / strict field F1 | 0.510 / 0.9229 | 0.932 / 0.9932 |
| 22 real public documents (US federal specimens) | strict F1 / document exact | 0.639 / 0.18 | 0.882 / 0.45 |
| General check: GSM8K / MMLU / IFEval / BFCL simple | accuracy | 0.930 / 0.713 / 0.573 / 0.920 | 0.910 / 0.702 / 0.593 / 0.915 |

On the real documents, Mistral Large 3 scores 0.890 / 0.50 and Claude Sonnet 5.5 0.952 / 0.68.

Strict field F1 counts a field right only when the value is right (after type normalisation) and the evidence is a
verbatim quote that covers a place where the document states that field; an answer for a field the document does
not state counts as a false positive. Every number comes from a logged run: the logs and the replies behind them are
in `groundex/results/runs/` of the code repository, where `results/runs/README.md` maps each number to its files.

## Training data

- Generated documents from a seeded generator (10 document families, 2 of them never in training; eval-only layouts):
  the targets are built from the generator's records, so no model wrote the labels.
- LLM rewrites of training documents (Nebius Token Factory: gpt-oss-120b, Qwen3.8-27B, DeepSeek-V4.1-Flash), kept
  only when every stated value survives verbatim.
- General instruction rows answered by the base model itself (UltraChat prompts, GSM8K questions) to keep general
  skills.
- Full dataset: [trebell/groundex-data](https://huggingface.co/datasets/trebell/groundex-data).

## Limitations

- English documents; the 10 document families of the generator. Real-document results are on 22 documents only.
- Frontier models (Claude Sonnet 5.5, Mistral Large 3) are still ahead on whole-document exactness on real documents.
- Evidence must be verbatim: a document that rewrites a value between two places is judged against the place
  labelled in the eval.
