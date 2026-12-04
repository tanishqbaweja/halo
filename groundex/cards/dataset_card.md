---
license: apache-2.0
language: [en]
task_categories: [text-generation]
tags: [information-extraction, grounded-extraction, synthetic, halo-competition]
pretty_name: groundex grounded extraction
---

# groundex: grounded document extraction data

Made for the **White Circle Halo Competition** (`ft-mistral` track). The model trained on it,
`<model repo>`, was trained with **Halo** (White Circle's post-training framework). Writeup: `<writeup URL>`.

## What it is

Documents (invoices, lab reports, leases, bank statements, purchase orders, receipts, payslips, offer letters; eval
also has insurance claims and utility bills) with a list of fields to extract and the reference answer: JSON where
each value carries the passage of the document that states it, and fields the document does not state are `null`.

## How it was made

Every document is generated from a sampled record by the `groundex` generator (code: `<fork URL>/groundex`), so the
answers are known by construction: no model wrote the labels. The renderers mark where each value is stated; the
gold keeps the value, its text in the document, and those positions. Documents come in several layouts per kind, with
scan-style noise and page breaks on some; eval layouts and two eval-only document kinds never appear in training.
General rows: public prompts (UltraChat 200k, GSM8K; MIT) answered by the base model itself, to keep its general skills.

| Split / config | Rows | Produced by |
|---|---|---|
| `train` | | generator 0.1.0, `--split train --seed 100` |
| `general` | | base model answers (temperature 0.15) to public prompts |
| `eval` | | generator 0.1.0, `--split eval --seed 1` |

Fresh eval items of the same kind: `python -m groundex.generate --split eval --seed <any> --n <n>`.

## Overlap checks

Exact and near-duplicate (MinHash, word 5-grams, Jaccard >= 0.8) overlap between training and eval documents:
`<numbers from groundex.dedup>`.

## Limitations

Synthetic documents: realistic layouts and formats from nine countries, but not real people or companies. Amounts and
deductions are internally consistent, not statutory calculations. English only.
