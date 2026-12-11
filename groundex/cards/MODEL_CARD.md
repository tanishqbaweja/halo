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
(`groundex/`). Writeup: [huggingface.co/spaces/trebell/groundex](https://huggingface.co/spaces/trebell/groundex).
Live demo: [huggingface.co/spaces/trebell/groundex-demo](https://huggingface.co/spaces/trebell/groundex-demo) (one
24 GB GPU; it sleeps when idle and takes a few minutes to wake).

## How to use

The model expects the system turn and user turn of `groundex/prompt.py` (code repository). System turn:

```text
You extract information from documents. You answer with one JSON object and nothing else, and you never state a value the document does not support.
```

The user turn holds fixed instructions (`_INSTRUCTIONS` in `prompt.py`: reply with exactly the listed keys in order;
`{"value", "evidence"}` with the shortest verbatim passage, or `null`; formats for dates, numbers and enums), then
`Fields:` with one line per field (`- name (type): description`), then the document between triple quotes. A
logged reply (part of it), on the EPA's public-domain sample leave and earnings statement from the real-document
evaluation (`results/runs/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl`, item real-0006). The base model
read 44.00 and 75.00 from the ADJUSTED column instead of CURRENT; this model quotes the whole table row:

```json
{"income_tax": {"value": 201.12, "evidence": "| Federal Taxes |  |  | 44.00 | 201.12 | 3,013.34 |"}, "social_security": {"value": 106.2, "evidence": "| OASDI Tax | 6.2 |  | 75.00 | 106.20 | 1,832.79 |"}, "job_title": null}
```

Serve with vLLM:

```bash
vllm serve trebell/ministral3-8b-groundex --max-model-len 16384 --config-format hf --load-format hf --tokenizer-mode hf
```

To score that server with the repository's eval, set `SERVED_MODEL_NAME=trebell/ministral3-8b-groundex` and
`VLLM_SERVER_URL=http://<host>:<port>/v1`, or start the server with `--served-model-name model` (the eval's default
name); keep `--model trebell/ministral3-8b-groundex`, which keys the eval's output folder and reply cache.

## Results

| Set | Metric | Base | This model |
|---|---|---|---|
| Generated eval, generator seeds 1-3 x 500 items (eval-only layouts; 2 document families never trained on; seed 1 was the development set) | document exact (mean) | 0.543 | 0.927 |
| same | strict field F1 (mean) | 0.9255 | 0.9937 |
| same | answers for fields the document does not state | 2.7-5.1% | 0.3-1.4% |
| Generated eval, seed 4 (500 items, run after the model was chosen: never used for a decision) | document exact / strict field F1 | 0.510 / 0.9229 | 0.932 / 0.9932 |
| 22 real public documents (US federal specimens) | strict F1 / document exact | 0.639 / 0.18 | 0.882 / 0.45 |
| same (post-hoc, 2026-12-07) | value F1 / documents with every value right | 0.880 / 7 of 22 | 0.929 / 14 of 22 |
| same (post-hoc) | strict F1 with table markup ignored in the evidence check | 0.777 | 0.882 |
| Generated eval seeds 1-4, the 2 families never trained on (414 items; post-hoc) | document exact / answers for absent fields | 0.413 / 5.16% | 0.833 / 4.35% |
| General check (first, smaller sets): GSM8K / MMLU / IFEval / BFCL simple | accuracy | 0.930 / 0.713 / 0.573 / 0.920 | 0.910 / 0.702 / 0.593 / 0.915 |
| General check (2026-12-07): 1,319 GSM8K / 1,100 MMLU / 541 IFEval / 400 BFCL items, default system prompt | accuracy | 0.9409 / 0.71 / 0.5767 / 0.8625 | 0.9363 / 0.71 / 0.597 / 0.87 |
| Generated eval, seeds 5 and 6 (2026-12-07, never used for a decision) | document exact | 0.524 / 0.528 | 0.926 / 0.932 |
| Seed 4, other ways to get there (2026-12-07) | document exact | base with 3 worked examples 0.624; with schema-constrained decoding 0.550; Ministral 3 14B zero-shot 0.634 | 0.932 |
| Reworded field names and descriptions (2026-12-07) | document exact, seed 4 / 22 real documents | 0.526 / 0.1818 | 0.902 / 0.2727 |
| 14 new public documents, 168 fields judged blind by two Claude Opus 5.5 sub-agents (2026-12-07; no gold labels) | share of fields right (a right value with a verbatim quote, or null when not stated) | 0.7202 | 0.9702 |
| 27 more public documents of mostly new kinds, 324 fields judged blind by three open models on Nebius Token Factory (2026-12-10; no gold labels; post hoc, counting every field of a reply that does not parse as wrong: 0.6997 -> 0.7988) | share of fields fully right, judges' majority | 0.7276 | 0.8978 |
| SROIE: 712 receipt images (626 distinct receipts and 86 duplicate copies), labels by the ICDAR 2019 organisers (2026-12-08; a third-party benchmark; a retrain with training seed 7 gets value F1 0.8884; on the distinct receipts, post-hoc: value F1 0.8568 -> 0.9115, every value right 0.5607 -> 0.7029) | value F1 / receipts with every value right / strict F1 | 0.8558 / 0.559 / 0.6931 | 0.9123 / 0.7065 / 0.797 |
| NuExtract 2.0 8B, an open extraction model, values only (2026-12-08): SROIE / seed 4 / 22 real documents (on the 626 distinct SROIE receipts, post-hoc: 0.7348 against 0.7029, within noise) | documents with every value right | NuExtract: 0.7458 / 0.5 / 0.1818 | 0.7065 / 0.95 / 0.6364 |
| The manifest's run.command (`bash groundex/scripts/train.sh`, seed 42) retrained twice in the public Halo image (2026-12-08; not this checkpoint) | document exact, seeds 1 / 2 / 3 | - | 0.924 / 0.93 / 0.914; 0.926 / 0.934 / 0.918 |
| The same recipe retrained with training seed 7 (2026-12-07; not this checkpoint) | document exact, seeds 1 / 2 / 3, seed 4, real | - | 0.904 / 0.928 / 0.918, 0.94, 0.3636 |

On the real documents, Mistral Large 3 scores 0.890 / 0.50 and Claude Sonnet 5.5 0.952 / 0.68. Mistral Large 3 is
more accurate on values (value F1 0.983, every value right on 18 of 22 documents). The post-hoc rows come from
`groundex/results/secondary.json` (`python -m groundex.secondary`).

Strict field F1 counts a field right only when the value is right (after type normalisation) and the evidence is a
verbatim quote that covers a place where the document states that field; an answer for a field the document does
not state counts as a false positive. Every model score traces to saved replies in `groundex/results/runs/` of the code
repository (`results/runs/README.md` maps each number to its files), except the first, smaller
general check (base model and this model), whose per-item answers were not saved (totals in the run folders); the 2026-12-07 rows come from
`groundex/results/evidence.json` and `public_docs.json` (the seed-7 row from
`results/runs/20261207-sft-seed7/eval/summary.json`, the L4 numbers from `results/runs/20261207-local-feasibility`, the SROIE row from `groundex/results/sroie.json`, the NuExtract row from `groundex/results/nuextract.json`),
and the manifest's points hold every base-vs-model pair in `groundex/results/*.json`. Besides eval seeds 1 to 3 (their mean), the 4,000-item probe and
the 22 real documents helped choose this model over SFT v2 (real: 0.45 against 0.32), with the general check as a guard; seeds 4-6, the reworded-field
sets and the 14 + 27 new public documents were never used for a decision (the 27-document row is from
`groundex/results/apps_panel.json`). On the 22 labelled real documents the three open judges of the 27-document check agree with the labels on 439 of 448 field verdicts (Cohen's kappa 0.9331) and measure nearly the same gain as the scorer (0.1696 against 0.1741; `groundex/results/judge_calibration.json`).

The White Circle study's seed-42 arms are published as research checkpoints, not as this model: [arm A](https://huggingface.co/trebell/groundex-wc-study-a) (the citation reward alone) and [arm B3](https://huggingface.co/trebell/groundex-wc-study-b3) (with White Circle).

Labels from two model families (2026-12-11, registered; `groundex/results/extra_labels.json`): Gemini 3.1 Pro (OpenRouter) and Nemotron-3-Ultra (Nebius) labelled the 41 judged public documents; on the 474 of 492 fields they agree on (their agreed labels match ours on 215 of 216 fields of the 22 specimen forms), fields fully right go 0.7215 -> 0.7743 (95% interval of the difference -0.044 to 0.1516): 0.6994 -> 0.9387 on the 14 earlier documents and 0.7331 -> 0.6881 on the 27 newer ones (within noise). Post hoc, on those 27 groundex's three SEC Form 4 replies do not parse and 48 of its quotes are longer than the scorer's 200 characters, 46 of them verbatim (with only that limit lifted: 0.7363 -> 0.8264). Train-to-eval similarity (2026-12-11, registered; `groundex/results/similarity.json`): the highest word 5-gram Jaccard of an evaluation document to any training document is 0.0604 for eval seeds 1-6 and under 0.02 for the 22 specimen forms, the 41 public documents and SROIE; only the 4,000 fresh documents, which share the training layouts, reach 0.487.

Groundex first, an API model for what it flags (2026-12-11, registered; `groundex/results/cascade.json`, from saved replies): the label-free quote check flags 14 of 500 seed-4 documents and 9 of the 22 specimen forms. With DeepSeek-V4.1-Flash answering the flagged fields, document exact is 0.952 on seed 4 (groundex alone 0.932, DeepSeek alone 0.902); on the 22, 14 of 22 with the flagged fields and 16 of 22 with the whole flagged documents, the same as sending every form to DeepSeek, while 13 forms stay local (a replay of saved replies, registered after both models' replies had been scored; the tie's interval is -0.18 to 0.18; DeepSeek was picked as the best API model on these same 22 forms, which also helped choose groundex's checkpoint). groundex's L4 time comes on top of the API cost, so the saving is documents sent out, not money.

White Circle as a second router for the cascade (2026-12-11, registered; `groundex/results/wc_router.json`; saved model replies and new White Circle checks): not a good router here. White Circle's API sees every document. On the 22 forms it flags two forms the quote check misses (stated fields left empty), and with DeepSeek-V4.1-Flash routing on either check gets 18 of 22 against 16, within noise (95% interval 0.0 to 0.227, two forms); with seven of the other nine API models it loses a form against the quote check alone, and on seed 4 it is below the quote check alone with all eight models. The cascade keeps the quote check.

API models through OpenRouter (2026-12-10, registered before any call; `groundex/results/api_references.json`): on seed 4, from groundex's own document generator, groundex (0.932) scores highest of the eight models run there, but within noise of DeepSeek-V4.1-Flash (0.902; paired difference 0.03, 95% interval -0.002 to 0.062, post hoc) and close to Gemma 4 31B (0.896), and both get more documents right on the two families groundex never trained on (92 and 91 of 103, against 88); on the 22 real documents five of ten score higher (DeepSeek-V4.1-Flash 0.7273, Gemini 3.8 Flash and Claude Haiku 5.5 0.6818, GPT-5.6 Terra 0.6364, GPT-5.6 Luna 0.5455, against 0.4545), and the cheap ones cost less per document than groundex's run on one L4 (GPU time only, model load excluded).

## Training data

- Generated documents from a seeded generator (10 document families, 2 of them never in training; eval-only layouts):
  the targets are built from the generator's records, so no model wrote the labels.
- LLM rewrites of training documents (Nebius Token Factory: gpt-oss-120b, Qwen3.8-27B, DeepSeek-V4.1-Flash), kept
  only when every stated value survives verbatim.
- General instruction rows answered by the base model itself (UltraChat prompts, GSM8K questions) to keep general
  skills. A retrain without them (2026-12-09, `results/ablations.json` in the code repository) still extracts
  generated documents but breaks tool calls (BFCL simple 0.0375 against 0.87: it repeats the call or makes up its
  result) and gets fewer SROIE receipts with every value right (0.632 against 0.7065); a retrain without the rewrites showed no
  measurable effect on any registered metric.
- Full dataset: [trebell/groundex-data](https://huggingface.co/datasets/trebell/groundex-data).

## Limitations

- English documents; the 10 document families of the generator. Real-document results are on 22 documents only, with
  labels drafted and reviewed by Claude Opus 5.5 agents (no person checked them; a blind second labelling by Gemini
  3.1 Pro, another model family, agreed on 220 of 224 fields).
- Eval items of the 8 training families reuse the training field wording; on the 2 families never trained on, the
  document exact gain holds but answers for absent fields barely drop (5.16% to 4.35%).
- More than half of the strict-F1 gain on real documents comes from quoting table markup verbatim (see the post-hoc
  row).
- Released in BF16 (17.85 GB). On one 24 GB L4 (measured 2026-12-07, vLLM 0.32.0, full 16,384-token context) it
  scores seed 4 document exact 0.936 and 9 of 22 real documents (H100: 0.932, 10 of 22), at a median 24.2 s per
  document; with vLLM's `--quantization fp8` on the same weights, 0.922 and 10 of 22 at a median 14.8 s.
- Frontier models (Claude Sonnet 5.5, Mistral Large 3) are still ahead on whole-document exactness on real documents.
- Evidence must be verbatim: a document that rewrites a value between two places is judged against the place
  labelled in the eval.
