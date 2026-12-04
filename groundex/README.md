# groundex: grounded document extraction for Ministral 3 8B (Halo Competition, `ft-mistral`)

A fine-tune of `mistralai/Ministral-3-8B-Instruct-2512-BF16`, trained with Halo, that reads a document and a list of
fields and replies with JSON in which every value carries the passage of the document it came from, and fields the
document does not state are `null`. It is meant to run locally, so private documents (invoices, lab reports, leases,
payslips, statements...) never leave the machine, and every extracted value can be checked against its quote.

## What is here

| Path | What |
|---|---|
| `groundex/generate.py` | seeded generator of documents with gold answers by construction (`--split train/eval --seed --n`) |
| `groundex/families/` | document families: fields, record samplers, layouts; eval layouts are never used for training |
| `groundex/score.py` | deterministic scorer (no model, no judge) |
| `groundex/run_eval.py`, `scripts/eval.sh` | the eval: one command, any OpenAI-compatible server or a vLLM it starts |
| `groundex/sft.py`, `groundex/general.py` | SFT rows (reference answers built from the gold record) and general rows |
| `groundex/rl.py` | offline GRPO rows rewarded by the scorer |
| `groundex/dedup.py` | exact and near-duplicate check between training and eval documents |
| `groundex/general_check.py` | our stand-in for the general check (math, knowledge, IFEval, tool use) |
| `configs/` | Halo training configs |
| `modal_jobs/` | the Modal jobs every reported number came from |

## The task and the metric

Each item is a document plus 5-15 requested fields (name, type, description). The reply is one JSON object with exactly
those keys; each value is `{"value": ..., "evidence": "..."}` or `null`. A field counts as correct only if the value is
right after type normalisation (dates as ISO, numbers as numbers) **and** the evidence is copied verbatim from the
document and covers a place where the document states that field (quoting the right number from the wrong line does
not count). A `null` is correct only for a field the document does not state.

Reported: strict field F1 (headline), value F1, hallucination rate (non-null answers for absent fields), miss rate,
evidence validity, JSON validity, document exact match; per family.

## Run the eval

```bash
bash scripts/eval.sh --model <hub id or path> --seed 0            # starts vLLM, generates the eval split, scores
VLLM_SERVER_URL=http://host:8000/v1 bash scripts/eval.sh --model model --seed 0   # against a running server
python -m groundex.generate --split eval --seed <new seed> --n 300 --out fresh.jsonl   # fresh items
bash scripts/eval.sh --model <hub id> --seed 0 --data fresh.jsonl
```

## Results

(to be filled from measured runs only)
