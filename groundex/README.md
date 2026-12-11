# groundex: grounded document extraction for Ministral 3 8B (Halo Competition, `ft-mistral`)

A fine-tune of `mistralai/Ministral-3-8B-Instruct-2512-BF16`, trained with Halo, that reads a document and a list of
fields and replies with JSON in which every value carries the passage of the document it came from, and fields the
document does not state are `null`. It is meant to run locally, so private documents (invoices, lab reports, leases,
payslips, statements...) never leave the machine, and every extracted value can be checked against its quote.

White Circle study models (research checkpoints, not the entry's model): arm A, the citation reward alone (https://huggingface.co/trebell/groundex-wc-study-a), and arm B3, with White Circle judging contested answers (https://huggingface.co/trebell/groundex-wc-study-b3).

Check any model's quotes (the registered verify-then-trust rule, field by field, no labels): `python -m groundex.quote_check --document doc.md --fields fields.txt --reply reply.json`; the showcase's Quote check page runs the same module in the browser.

Interactive showcase, built with Lovable: https://groundex-results-atlas.lovable.app (its Try it page can also fetch a public page or PDF with Firecrawl, through a Lovable Cloud server route capped at 100 Firecrawl credits a day). It reads `explorer/*.json`, which `scripts/explorer_data.py`, `explorer_examples.py`, `explorer_extras.py` and `explorer_study.py` generate from the results and the published dataset.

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
| `groundex/secondary.py` | post-hoc secondary analyses of saved replies (value F1, markup-tolerant evidence, intervals, family split) |
| `scripts/build_sroie.py`, `scripts/sroie_report.py` | the SROIE check: items rebuilt from the public mirror (organisers' labels), and their scoring into `results/sroie.json` |
| `modal_jobs/eval_nuextract.py`, `scripts/nuextract_report.py` | the open-extractor baseline (NuExtract 2.0 8B, values only) and its scoring into `results/nuextract.json` |
| `scripts/check_numbers.py` | checks every decimal and percentage in the writeup, the cards and SUBMISSION.md against the results |
| `writeup/` | the source of the writeup Space ([huggingface.co/spaces/trebell/groundex](https://huggingface.co/spaces/trebell/groundex)) |
| `configs/`, `scripts/train.sh` | Halo training configs; `train.sh` retrains the released model with the submitted recipe and merges it (the manifest's run.command) |
| `demo/` | the live demo Space ([huggingface.co/spaces/trebell/groundex-demo](https://huggingface.co/spaces/trebell/groundex-demo)): vllm serve with the eval's flags behind a Gradio page |
| `modal_jobs/` | the Modal jobs behind the GPU runs (training, sampling, vLLM evals, the train.sh check), the demo's cost guard, and `serve.py`, the released model on one L4 behind the showcase's Try it page (scaled to zero, keyed, capped; checked by `scripts/serve_check.py`) |

## The task and the metric

Each item is a document plus 7-19 requested fields (name, type, description), up to four of which the document does
not state. The reply is one JSON object with exactly those keys; each value is `{"value": ..., "evidence": "..."}` or
`null`. A field counts as correct only if the value is right after type normalisation (dates as ISO, numbers as
numbers) **and** the evidence is copied verbatim from the document and covers a place where the document states that
field (quoting the right number from the wrong line does not count). A `null` is correct only for a field the document
does not state.

Reported: document exact match (the headline: every requested field of a document right), strict field F1, value F1,
hallucination rate (non-null answers for absent fields; the writeup calls it unstated fields answered), miss rate, evidence validity, JSON validity; per family.

## Run the eval

```bash
bash scripts/eval.sh --model <hub id or path> --seed 1            # starts vLLM, generates 500 eval items, scores
SERVED_MODEL_NAME=model VLLM_SERVER_URL=http://host:8000/v1 bash scripts/eval.sh --model <hub id> --seed 1   # against a running server
bash scripts/eval.sh --model <hub id> --seed 1 --data items.jsonl  # items from a file instead of the generator
```

Decoding is greedy, so `--seed` chooses the eval items: it is also the generator seed unless `--gen-seed` is given.
Seeds 1, 2 and 3 are the reported runs: seed 1 was the development eval set, and seeds 2 and 3 were first used for the
final comparison (base, SFT v2, SFT v3; the mean over seeds 1 to 3), together with the 4,000-item probe, the 22 real
documents and the general check as a guard (real: 0.45 for
SFT v3 against 0.32 for SFT v2). Seed 4 was generated after the model was chosen and never used for a decision; seeds
5 and 6 were added on 2026-12-07. Any other seed generates
fresh items from the eval-only layouts.

With your own server, start it the way the measured runs did: `vllm serve <hub id> --served-model-name model
--max-model-len 16384 --config-format hf --load-format hf --tokenizer-mode hf --enable-auto-tool-choice
--tool-call-parser mistral` (the tool flags do not affect the extraction requests). A server started without
`--served-model-name` serves the model under its hub id: then set `SERVED_MODEL_NAME` to that id. Keep `--model` the
hub id either way: it keys the output folder and the reply cache, so two models never share cached replies. The
measured runs used a CUDA 13.0.2 image with vLLM 0.32.0 installed by pip. The script also ran unchanged in Halo's own
vLLM image (`public.ecr.aws/whitecircle/halo:vllm-0.32.0-1.3.0`), on Modal, which cleared the image's entrypoint
(`vllm serve`) and added a `python` link and Modal's client package for its own runtime: there it gave 0.506 / 0.622 /
0.51 (base) and 0.920 / 0.934 / 0.924 (groundex) on seeds 1-3, 3.6 to 4.6 minutes per seed from an empty cache (a
first groundex seed-1 run there gave 0.922 in 4.8 minutes; `results/runs/20261208-eval-halo-image`). In Docker,
overriding the entrypoint (`--entrypoint bash`) should be the only change; that route was not run.

## Results

Final model: SFT v3, one Halo SFT stage (`configs/sft-ministral3-8b-lora-v3.yaml`, seed 42; the same recipe reading the
dataset from the Hub is `configs/sft-ministral3-8b-lora-final.yaml`). Every number below is in `results/final.json`
(greedy decoding, vLLM 0.32.0, one H100).

| Eval set | Metric | Base | SFT v3 |
|---|---|---|---|
| Generated eval, generator seeds 1 / 2 / 3, 500 items each | document exact | 0.506 / 0.614 / 0.508 (mean 0.543) | 0.920 / 0.934 / 0.926 (mean 0.927) |
| same | strict field F1 | 0.9193 / 0.9318 / 0.9254 (mean 0.9255) | 0.9935 / 0.9939 / 0.9938 (mean 0.9937) |
| Generated eval, seed 4, 500 items: run after the model was chosen, never used for a decision | document exact / strict field F1 | 0.510 / 0.9229 | 0.932 / 0.9932 |
| 22 real public documents (US federal specimens) | strict field F1 / document exact | 0.639 / 0.18 | 0.882 / 0.45 |
| General check (first, smaller sets: 200 / 275 / 541 / 200 items): GSM8K / MMLU / IFEval / BFCL simple | accuracy | 0.930 / 0.713 / 0.573 / 0.920 | 0.910 / 0.702 / 0.593 / 0.915 |

On the real documents, Mistral Large 3 scores 0.890 / 0.50 and Claude Sonnet 5.5 0.952 / 0.68. A post-hoc look at the
same replies (`results/secondary.json`, 2026-12-07) adds value-level numbers: documents with every value right go
from 7 to 14 of 22 (Mistral Large 3: 18), and more than half of the strict-F1 gain on real documents comes from
quoting table markup verbatim. On the two eval families never trained on, document exact rises 0.413 -> 0.833 but
answers for absent fields barely drop (0.0516 -> 0.0435). The training data has
no exact or near duplicate of any eval document (`results/contamination.json`). Every run's logs, and the replies behind
these numbers (the first, smaller general check kept totals only, for the base model and SFT v3), are in `results/runs/`: `results/runs/README.md` maps each number to its files and shows how to recompute
it, and `results/EXPERIMENTS.md` describes every run of the build, failed ones included.

Later checks (2026-12-07 and 2026-12-08; `results/evidence.json`, `results/public_docs.json`; the manifest's points
hold every base-vs-model pair in `results/*.json`): the untouched eval seeds 5 and 6 give 0.524 -> 0.926 and 0.528 -> 0.932 document exact. On seed 4 the base
model with 3 worked examples scores 0.624, with schema-constrained decoding 0.550, and Ministral 3 14B zero-shot
0.634. With reworded field names and descriptions, seed 4 goes 0.526 -> 0.902, but the real documents only
0.1818 -> 0.2727. On 14 new public documents judged blind field by field by two Claude Opus 5.5 sub-agents, the share of fields right (a right value with a verbatim quote, or null when not stated) goes 0.7202 ->
0.9702. On SROIE, 712 receipt images (626 distinct receipts and 86 duplicate copies) with labels made by the ICDAR 2019
organisers, value F1 goes 0.8558 -> 0.9123 and receipts with every value right 0.559 -> 0.7065 (`results/sroie.json`;
on the 626 distinct receipts, post-hoc: 0.8568 -> 0.9115 and 0.5607 -> 0.7029, `results/sroie_posthoc.json`). The open
extractor NuExtract 2.0 8B, scored on values only, gets more of those receipts with every value right (0.7458; 0.7348 against
0.7029 on the distinct receipts, within noise) but fewer documents on seed 4 (0.5 against 0.95) and the real set
(0.1818 against 0.6364), where it answers many fields the document does not state (`results/nuextract.json`). The larger general check (1,319 / 1,100 / 541 / 400 items, two system prompts) shows no drop beyond 0.6
points. The manifest's run.command (`bash groundex/scripts/train.sh`, from the repository root; 52.0 minutes on one H100
from empty caches), retrained in the public Halo image, gives 0.924 / 0.93 / 0.914 on seeds 1-3, and 0.926 / 0.934 / 0.918
in a second run (the released checkpoint: 0.920 / 0.934 / 0.926). On one 24 GB L4 the model scores 0.936 on seed 4 (H100: 0.932) and gets 9 of 22 real documents fully right
(H100: 10; `results/EXPERIMENTS.md`, 20261207-local-feasibility).

Data ablations (2026-12-09, `results/ablations.json`; registered before training: a removed component matters on a
metric if the drop is larger than the seed-7 retrain's distance from the released model and its 95% CI excludes 0):
without the 907 general rows the model still extracts (seed 4: 0.956), but tool calls break (BFCL simple 0.87 ->
0.0375: it repeats the right call or makes up its result) and SROIE receipts with every value right fall from 0.7065
to 0.632 (also on the 626 distinct receipts, post-hoc). SROIE value F1 (0.9123 -> 0.887) passes on the 712 images but
not on the 626 distinct receipts (a drop of 0.0228 against seed 7's 0.0244). Without the 841 Token Factory rewrites no
registered metric passes: the largest drop, real documents fully right 0.4545 -> 0.3182, is larger than seed 7's
0.0909 but its CI reaches 0. Retraining with another seed moves SROIE value F1 by 0.024 (seed 7: 0.8884).

Verify-then-trust (2026-12-10, registered before computing; `results/verify_then_trust.json`): if a user accepts an
answered field without review only when its quote is verbatim and carries the value (arm A's label-free check), on
the 22 real documents 0.9184 of groundex's answered fields pass against 0.7021 of the base model's, and the accepted
values are right 0.9481 against 0.9192 of the time (within noise on these 22 documents: +0.029, 95% interval
-0.0114 to 0.075; outside noise on seed 4 and SROIE). The check is no safety net for the remaining errors, which come
with a quote that carries them: it sends 2 of groundex's 9 wrong values on the real documents to review, and 5 of
243 on SROIE (of the 238 it accepts, 101 are addresses, mostly cut at another point than the label, 84 company
names, about half of them a different name from the label's, 43 totals from another line and 10 dates).

Label audit (2026-12-10, registered before any call; `results/label_audit.json`): labelling the 22 real documents
blind with groundex's prompt, Gemini 3.1 Pro (through OpenRouter; another model family than the Claude agents that
drafted the labels) agrees with them on 220 of 224 fields (0.9821; stated vs not stated: kappa 0.9899). Three of
the four differences are where a value starts or ends; the fourth is "SEE SCHEDULE" given as a ship-to address.

Real applications judged by open models (2026-12-10, registered before any call; `results/apps_panel.json`): 27 more
public documents of 17 kinds, mostly new to groundex (Medicare notices, benefit summaries, NHTSA recall reports, SEC
Form 4 filings, FDA warning letters, food recall notices and others), picked from Firecrawl search results and
scraped with Firecrawl, with 12 fields each written by gpt-oss-120b. Three judges from other model families on Nebius Token Factory (DeepSeek-V4-Pro,
GLM-5.4, Kimi-K3.1-Pro), blind to which model wrote which reply, find 0.8978 of groundex's fields fully right against
0.7276 of the base model's (difference 0.1703, 95% interval 0.0563 to 0.2857; Fleiss' kappa 0.8898; one judge's call
on one document gave no verdict). Nearly all of the difference is verbatim evidence: with a right value counted
right whatever its quote, the base model has 302 of 323 fields and groundex 307. Two documents are newer editions of
two Medicare notices among the 22 real documents; without them (post hoc) the difference is 0.1873. groundex's
replies to the three SEC Form 4 filings do not parse as JSON (they copy Markdown escapes into JSON strings); counting every field of such a reply as wrong (post
hoc) gives 0.7988 against 0.6997. The same judges rejudged the 14 documents of the first real-applications check and
agree with its verdicts on 331 of 336 field verdicts (Cohen's kappa 0.9694). No gold labels: a check, not a benchmark. On the 22 labelled real documents the same three judges agree with the labels on 439 of 448 field verdicts (Cohen's kappa 0.9331) and measure nearly the same gain as the scorer (0.1696 against 0.1741; `results/judge_calibration.json`).

Labels from two model families (2026-12-11, registered; `results/extra_labels.json`): Gemini 3.1 Pro (OpenRouter) and Nemotron-3-Ultra (Nebius) labelled the 41 judged public documents; on the 474 of 492 fields they agree on (their agreed labels match ours on 215 of 216 fields of the 22 specimen forms), fields fully right go 0.7215 -> 0.7743 (95% interval of the difference -0.044 to 0.1516): 0.6994 -> 0.9387 on the 14 earlier documents and 0.7331 -> 0.6881 on the 27 newer ones (within noise). Post hoc, on those 27 groundex's three SEC Form 4 replies do not parse and 48 of its quotes are longer than the scorer's 200 characters, 46 of them verbatim (with only that limit lifted: 0.7363 -> 0.8264). Train-to-eval similarity (2026-12-11, registered; `results/similarity.json`): the highest word 5-gram Jaccard of an evaluation document to any training document is 0.0604 for eval seeds 1-6 and under 0.02 for the 22 specimen forms, the 41 public documents and SROIE; only the 4,000 fresh documents, which share the training layouts, reach 0.487.

Groundex first, an API model for what it flags (2026-12-11, registered; `results/cascade.json`, from saved replies): the label-free quote check flags 14 of 500 seed-4 documents and 9 of the 22 specimen forms. With DeepSeek-V4.1-Flash answering the flagged fields, document exact is 0.952 on seed 4 (groundex alone 0.932, DeepSeek alone 0.902); on the 22, 14 of 22 with the flagged fields and 16 of 22 with the whole flagged documents, the same as sending every form to DeepSeek, while 13 forms stay local (a replay of saved replies, registered after both models' replies had been scored; the tie's interval is -0.18 to 0.18; DeepSeek was picked as the best API model on these same 22 forms, which also helped choose groundex's checkpoint). groundex's L4 time comes on top of the API cost, so the saving is documents sent out, not money.

White Circle as a second router for the cascade (2026-12-11, registered; `results/wc_router.json`; saved model replies and new White Circle checks): not a good router here. White Circle's API sees every document. On the 22 forms it flags two forms the quote check misses (stated fields left empty), and with DeepSeek-V4.1-Flash routing on either check gets 18 of 22 against 16, within noise (95% interval 0.0 to 0.227, two forms); with seven of the other nine API models it loses a form against the quote check alone, and on seed 4 it is below the quote check alone with all eight models. The cascade keeps the quote check.

API models through OpenRouter (2026-12-10, registered before any call; `results/api_references.json`): on seed 4, from groundex's own document generator, groundex (0.932) scores highest of the eight models run there, but within noise of DeepSeek-V4.1-Flash (0.902; paired difference 0.03, 95% interval -0.002 to 0.062, post hoc) and close to Gemma 4 31B (0.896), and both get more documents right on the two families groundex never trained on (92 and 91 of 103, against 88); on the 22 real documents five of ten score higher (DeepSeek-V4.1-Flash 0.7273, Gemini 3.8 Flash and Claude Haiku 5.5 0.6818, GPT-5.6 Terra 0.6364, GPT-5.6 Luna 0.5455, against 0.4545), and the cheap ones cost less per document than groundex's run on one L4 (GPU time only, model load excluded).

![Document exact on the generated eval and strict F1 on real documents](results/main_results.png)

A study with Halo's offline GRPO (`groundex/grpo_rows.py`, `configs/grpo-ministral3-8b-lora.yaml`, two training
seeds): a label-free reward that checks only that each value is quoted verbatim teaches the model to fill fields the
document does not state from related lines; adding a White Circle policy term that judges only the contested fills
prevents it. A code-only control (the same penalty without White Circle's verdict) stops the fills too, but leaves
more stated fields empty (69 against 24 on the generated eval at seed 42). Numbers in
`results/white_circle_study.json`; every arm and seed with its costs in `results/white_circle_table.json`.

![Answers for absent fields: start, citation reward, with White Circle, and the code-only control](results/white_circle_study.png)

White Circle as a training monitor (`results/wc_monitor.json`): arms A and B3 retrained at seed 42 with a checkpoint
every 34 steps, each checkpoint answering 500 of the fresh documents (`modal_jobs/wc_monitor.py`,
`scripts/wc_monitor_report.py`). Without the policy, replies filling an unstated field go from 7 to 55 by step 68,
fall to 11 at step 102 and stay at 23-31 from step 136 to step 340, and White Circle's unstated-field flags rise with
them (12.4% to 19.4%, 13.4% at step 102, then about 16%); with it (B3) they stay at 1-8 and 11.6-12.8%. The B3 retrain
drifted after step 238 (valid replies 77.4% at step 306 and 78% at step 340), which the missed-field policy picks up
(about 4% to 20%).

![Arms A and B3 at every checkpoint: fills of absent fields, White Circle's unstated-field and missed-field flags, valid replies](results/wc_monitor.png)
