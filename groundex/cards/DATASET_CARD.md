---
license: apache-2.0
language: [en]
tags: [information-extraction, grounded-extraction, synthetic, halo-competition]
configs:
- config_name: sft
  data_files: sft/train.jsonl
- config_name: eval
  data_files: [eval/eval-s1.jsonl, eval/eval-s2.jsonl, eval/eval-s3.jsonl]
- config_name: real
  data_files: real/items.jsonl
---

# Grounded extraction: training and evaluation data (DRAFT: published only with the participant's OK)

Data for fine-tuning Ministral 3 8B to extract fields from documents with a verbatim quote for every value, made
for White Circle's Halo Competition. Code that generates and checks all of it: `groundex/` in the code repository.

## Splits

| Config | Rows | What |
|---|---|---|
| `sft` | TBD | Halo SFT rows (`messages`: system, user, assistant). Extraction rows: generated documents (generator seed 100, and 1,000 "hard" documents, seed 500) and LLM rewrites of generated documents; targets are built from the generator's records. General rows: UltraChat prompts and GSM8K questions answered by the base model (Ministral 3 8B through Mistral's API), to keep general skills. |
| `eval` | 3 x 500 | The eval split, generator seeds 1, 2, 3: eval-only layouts of the 8 training families plus 2 families that never appear in training (insurance claims, utility bills). Each item: document, requested fields (name, type, description, options), gold value, verbatim reference evidence, anchor spans. |
| `real` | 22 | Real public specimen documents from US federal sources (CFPB, FDIC, CMS, GSA, DOI, EPA, VA, ONC, NLM, NIH, Treasury, FTC, Federal Reserve Board, Navy, DOE; US government works, public domain), with hand-checked labels; values are the documents' own fictitious sample data. |

## How it was made

- Generator (no model): seeded Python; each document family has train and eval layouts, scan noise, misread digits,
  page furniture and wrapping text; the "hard" profile (train split only) raises the noise and asks for more fields
  the document does not state.
- Rewrites (Nebius Token Factory: `openai/gpt-oss-120b`, `Qwen/Qwen3.8-27B`, `deepseek-ai/DeepSeek-V4.1-Flash-1017`):
  kept only when every stated value survives verbatim and no new number appears; anchors recomputed.
- Real documents: scraped with Firecrawl from the public URLs listed in each item (`source_url`), cropped to the
  specimen, labels drafted with model help and every one reviewed by hand; restatements of a field are accepted as
  alternative evidence.
- Overlap: 0 exact and 0 near duplicates (MinHash on word 5-grams, Jaccard 0.8) between training documents and any
  eval set (report: `groundex/results/contamination.json` in the code repository).

## Licence

Generated data and labels: Apache-2.0. Real documents: US federal government works (public domain), source URLs kept.
General rows: prompts from UltraChat 200k (MIT) and GSM8K (MIT); answers by Ministral 3 8B (Apache-2.0).
