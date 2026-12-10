---
license: apache-2.0
language: [en]
tags: [information-extraction, grounded-extraction, synthetic, halo-competition]
configs:
- config_name: sft
  data_files: sft/train.jsonl
- config_name: eval_s1
  data_files: eval/eval-s1.jsonl
- config_name: eval_s2
  data_files: eval/eval-s2.jsonl
- config_name: eval_s3
  data_files: eval/eval-s3.jsonl
- config_name: eval_s4
  data_files: eval/eval-s4.jsonl
- config_name: real
  data_files: real/items.jsonl
- config_name: probe
  data_files: eval/probe-s900-s901.jsonl
  chunksize: 67108864
- config_name: study_rows_citation
  data_files: study/arm-a-citation.jsonl
- config_name: study_rows_citation_whitecircle
  data_files: study/arm-b3-citation-whitecircle.jsonl
- config_name: study_items
  data_files: study/items-hard-s400.jsonl
- config_name: study_whitecircle_verdicts
  data_files: study/whitecircle-verdicts.jsonl
- config_name: eval_s5
  data_files: eval/eval-s5.jsonl
- config_name: eval_s6
  data_files: eval/eval-s6.jsonl
- config_name: eval_renamed
  data_files: eval/eval-s4-renamed.jsonl
- config_name: real_renamed
  data_files: real/items-renamed.jsonl
- config_name: public_docs
  data_files: public/items.jsonl
---

# Grounded extraction: training and evaluation data

Data for fine-tuning Ministral 3 8B to extract fields from documents with a verbatim quote for every value, made
for White Circle's Halo Competition. Writeup: [huggingface.co/spaces/trebell/groundex](https://huggingface.co/spaces/trebell/groundex).
Code that generates and checks all of it: `groundex/` in the
[code repository](https://github.com/tanishqbaweja/halo/tree/work/groundex).

## Splits

| Config | Rows | What |
|---|---|---|
| `sft` | 6,748 | The training file of the released model: Halo SFT rows (`messages`: system, user, assistant); 5,841 extraction rows and 907 general rows. Halo's config holds out 2% as its validation split, so the model trained on 6,613 of them (135 held out). Extraction rows: generated documents (generator seed 100, and 1,000 "hard" documents, seed 500) and LLM rewrites of generated documents; targets are built from the generator's records. General rows: UltraChat prompts and GSM8K questions answered by the base model (Ministral 3 8B through Mistral's API), to keep general skills. |
| `eval_s1` ... `eval_s4` | 4 x 500 | The eval split, generator seeds 1-4 (seed 1 was the development eval set; seeds 2 and 3 were first used for the final comparison; seed 4 was generated after the model was chosen): eval-only layouts of the 8 training families plus 2 families that never appear in training (insurance claims, utility bills). Items of the 8 training families reuse the training field names, types and descriptions word for word; the 2 eval-only families use none of them. Each item: document, requested fields (name, type, description, options), gold value, verbatim reference evidence, anchor spans. |
| `real` | 22 | Real public specimen documents from US federal sources (CFPB, FDIC, CMS, GSA, DOI, EPA, VA, ONC, NLM, NIH, Treasury, FTC, Federal Reserve Board, Navy, DOE), with labels drafted and reviewed by Claude Opus 5.5 agents (no person checked them; a blind second labelling by Gemini 3.1 Pro, another model family, agreed on 220 of 224 fields); values are the documents' own fictitious sample data. Every row keeps `source_url`, `publisher` and `license` (the basis for republishing it). Three rows were made by contractors for the agency. `real-0005` (FTC consumer-education material) is republished because the FTC states that its consumer-education materials are in the public domain. For the other two (`real-0004`, ONC training material; `real-0010`, a DOE webinar deck prepared by Oak Ridge National Laboratory staff) the licence is not confirmed, so their text is not republished: they keep their labels, the URL, the crop markers and the SHA-256 of the scored text. `python -m groundex.real rebuild` (code repository; needs a Firecrawl key) restores `real-0004` and checks its hash; `real-0010` no longer scrapes to the same text, so the rebuilt file has 21 rows. Label versions: after the two reference models were scored on v1, five contestable fields were removed and alternative evidence anchors were added on four fields (values unchanged), before any fine-tuned model was scored. The set, with eval seeds 2-3 and the probe, helped choose the released model over SFT v2. |
| `probe` | 4,000 | Fresh train-split items (generator seeds 900 and 901, standard and "hard" profiles) never used for training: a larger check of answers for fields the document does not state. |
| `study_rows_citation`, `study_rows_citation_whitecircle` | 340 each | The offline-GRPO rows of the White Circle study (Halo format: `prompt`, `completions`, `rewards`; 16 completions per group, 14-15 in the seven groups where a sample did not finish: 5,432 in all), sampled from the SFT v2 checkpoint on hard train items. Rewards: the label-free citation reward, and the same minus 1.0 when White Circle flags a reply that answers a field another reply of its group leaves `null`. |
| `study_items` | 800 | The hard-profile train items (generator seed 400) the study's replies were sampled on, with gold records. |
| `study_whitecircle_verdicts` | 366 | White Circle's verdicts on the 1,519 distinct replies of those groups: per reply, the share of the four grounding policies that did not flag it. |
| `eval_s5`, `eval_s6` (made 2026-12-07; added to this dataset 2026-12-08) | 2 x 500 | Eval seeds 5 and 6, generated after the model was chosen and never used for a decision (`python -m groundex.generate --split eval --seed 5 --n 500` makes the same items). |
| `eval_renamed` (made 2026-12-07; added to this dataset 2026-12-08) | 500 | Eval seed 4 with reworded field names and descriptions (each field's `key` keeps its original name; the gold uses the new names; rewordings by openai/gpt-oss-120b, meaning checked by two sub-agents; checks in the code repository's `results/runs/20261207-renamed`). |
| `real_renamed` (made 2026-12-07; added to this dataset 2026-12-08) | 22 | The `real` rows with reworded field names and descriptions (ids end in `-rn`); the same two rows are pointers without text. |
| `public_docs` (made 2026-12-07; added to this dataset 2026-12-08) | 14 | The real-applications check: 14 more public specimen documents with 12 requested fields each and no gold answers (`stated` marks the fields the document states); `pub-05` is a pointer (its text's SHA-256 is kept) because its licence is not confirmed. The blind verdicts are in the code repository's `results/public_docs.json`. |

The 27 documents of the larger real-applications check (2026-12-10; fields written by openai/gpt-oss-120b, replies judged by three open models) are in the code repository's `results/runs/20261210-apps-panel/items-published.jsonl`, with 7 of them as pointers (texts written by private filers); the verdicts and the judges' reasons are in `results/runs/20261210-apps-panel/` and the tallies in `results/apps_panel.json`.

Each eval seed is its own configuration: the requested fields, and so the `gold` keys, differ by document family, so the seeds cannot share one schema in `datasets` (`load_dataset("trebell/groundex-data", "eval_s1")`). The evaluation code reads the JSONL files directly.

## How it was made

- Generator (no model): seeded Python; each document family has train and eval layouts, scan noise, misread digits,
  page furniture and wrapping text; the "hard" profile (train split only) raises the noise and asks for more fields
  the document does not state.
- Rewrites (Nebius Token Factory: `openai/gpt-oss-120b`, `Qwen/Qwen3.8-27B`, `deepseek-ai/DeepSeek-V4.1-Flash-1017`):
  kept only when every stated value survives verbatim and no new number appears; anchors recomputed.
- Real documents: found by a search for federal specimen documents with a licence basis checked per URL, scraped with
  Firecrawl from the public URLs listed in each item (`source_url`), cropped to the specimen; labels drafted by two
  Claude Code sub-agents (Claude Opus 5.5) and reviewed and edited by the coding agent (also Claude Opus 5.5); no
  person checked them. Code checks that every gold quote is verbatim and unique in its document; restatements of a
  field are accepted as alternative evidence. Five contestable fields were dropped after the two reference models had
  been scored on a first version, before any fine-tuned model was scored. 190 of the 224 requested fields reuse the
  training field wording.
- Overlap: 0 exact and 0 near duplicates (MinHash on word 5-grams, Jaccard 0.8) between training documents and any
  eval set (report: `groundex/results/contamination.json` in the code repository).

## Provenance and rebuild

- `provenance/sft-v3-rows.jsonl`: one row per row of `sft/train.jsonl`, by id. It gives the kind of row (generated,
  standard or hard profile; LLM rewrite; general), the generator seed, index, family and layout of generated rows,
  the rewriting model, style and source item of rewrites, and the prompt source and answering model of general rows.
  The training file: 4,000 standard and 1,000 hard generated documents, 841 rewrites (openai/gpt-oss-120b 291,
  Qwen/Qwen3.8-27B 249, deepseek-ai/DeepSeek-V4.1-Flash-1017 301), 907 general rows.
- `sources/`, the model-made inputs of the training file:
  - `rewrites-v1-kept.jsonl`: the 841 kept rewrites, with their gold anchors;
  - `rewrites-v1-raw.jsonl`: all 1,036 rewrite replies, with the reason each was kept or rejected;
  - `general-answers-ministral-8b-2512.jsonl`: the base model's 907 answers to the general prompts.
- `python scripts/rebuild_sft.py --rewrites sources/rewrites-v1-kept.jsonl --general
  sources/general-answers-ministral-8b-2512.jsonl --out train.jsonl` (code repository) rebuilds `sft/train.jsonl` byte
  for byte from these files and the generator (SHA-256 6871ecae...c708).

## Known flaws

- One kept rewrite (`train-300-000148-rw`) contains notes from the rewriting ("kept from original"), and five others
  mention "the original" document in passing.
- The generator's scan noise (misread letters and digits) also lands on some e-mail layouts, which a born-digital
  e-mail would not have.
- The general rows' GSM8K answers are the base model's own and were not checked against the gold answers: 9 of the
  300 end on a wrong number.
- About 1.1% of the gold quotes in the standard generated items (466 of 42,103) span two or more sentences, although
  the prompt asks for the shortest passage (one line or sentence). The scorer accepts any verbatim quote that covers
  the labelled place, so this affects the length of some training targets, not the scores.

## Licence

Generated data and labels: Apache-2.0. Real documents: US federal government works (public domain) as each row's
`license` states, source URLs kept; of the three contractor-made documents, `real-0005` is published (FTC public-domain statement) and `real-0004` and `real-0010` as labels and pointers only.
General rows: prompts from UltraChat 200k (MIT) and GSM8K (MIT); answers by Ministral 3 8B (Apache-2.0).
