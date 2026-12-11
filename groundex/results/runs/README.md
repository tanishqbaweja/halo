# Run logs and replies

The logs of the runs in [`../EXPERIMENTS.md`](../EXPERIMENTS.md), one folder per run id (the rewrite pilots and the
failed Modal setup attempts left none here), and the model replies behind every reported number. They are copies of
the build's run folders. In the logs, local paths, the Modal workspace name and one e-mail address in a generated
document were replaced by placeholders; nothing else was changed. Replies are unchanged apart from line endings. The
4,000-item probe replies are gzip-compressed (`.jsonl.gz`). Two reported results have no saved per-item answers: the first, smaller general check, of the base model and SFT v3 (totals only, in their run folders; the larger general check of 2026-12-07 kept every answer), and the first finished run of eval.sh in Halo's vLLM image (groundex, seed 1, document exact 0.922; totals only, in `20261208-eval-halo-image/result-attempt3-groundex-s1.json`).

## Where each reported number comes from

| Number (`results/*.json`) | Run | Files |
|---|---|---|
| Base model, generated eval seed 1; general check of the base model | `20261204-eval-base` | `summary.json`, `general_check.json`, `replies.jsonl`, `scored.jsonl`, `modal*.log`, `vllm.log`, `ifeval.log` |
| Base model, generated eval seeds 2 and 3 | `20261205-eval-base-fresh` | `modal.log`, `replies-s2.jsonl`, `replies-s3.jsonl` |
| SFT v3 (the released model), generated eval seed 1, probe, 22 real documents; general check of SFT v3 | `20261205-eval-b3-sftv3` | `modal-sftv3.log`, `sftv3/` |
| SFT v3, generated eval seeds 2 and 3 | `20261205-eval-queue`, `20261205-eval-v3-fresh` | `v3.log`; `replies-s2.jsonl`, `replies-s3.jsonl` |
| Base model and SFT v3, generated eval seed 4 (run after the model was chosen) | `20261205-eval-fresh-s4` | `modal-base.log`, `modal-sftv3.log`, `base/`, `sftv3/` |
| Base model, 22 real documents | `20261205-eval-real` | `modal-base.log`, `replies-base.jsonl` |
| Mistral Large 3 and Claude Sonnet 5.5, 22 real documents | `20261205-ref-real` | `mistral-large-v2/`, `sonnet-v2/` (the folders without `-v2` were scored on the first labels, since superseded) |
| SFT v3 training: 6,613 training rows (6,748 in the file, 2% held out), 828 steps, 3,066 s | `20261205-sft-v3` | `log/train.log`, `modal.log` |
| Contamination check (`contamination.json`) | `20261205-dedup-final` (all 22 real texts), `20261205-dedup-published` (the published files) | `report.json` |
| Real documents: the 24 scraped URLs; the labels' change from v1 to v2 (fields removed, evidence spans added; no document text); the rebuild of the pointer rows | `20261205-real-sources`, `20261205-real-rebuild` | `urls.txt`, `label-changes.json`; `rebuild.log` |
| Reproduce checks of the eval command (`20261207-repro-exact`: the manifest's exact eval command, finetune.eval_command, cold, after the output-folder fix: 4.6 minutes per seed) | `20261205-repro`, `20261205-repro-cold`, `20261206-repro-published`, `20261207-repro-exact` | `base.log`, `modal.log`, `modal-published.log`, `modal-base.log` |
| Probe, SFT v2 | `20261204-eval-probe-sft-v2` | `modal.log`, `replies.jsonl.gz` |
| White Circle study: start (SFT v2) | `20261204-eval-sft-v2`, `20261204-eval-probe-sft-v2`, `20261205-eval-real` | `replies.jsonl`, `replies.jsonl.gz`, `replies-sft-v2.jsonl` |
| Study, arm A (citation reward), training seed 42 | `20261205-grpo-ab-r1k` (training), `20261205-eval-ab-r1k` (eval) | `a/train.log`; `a/` |
| Study, arm B3 (citation + White Circle), seed 42 | `20261205-grpo-b3-r1k`, `20261205-eval-b3-sftv3` | `b3/train.log`; `b3/` |
| Study, arm A, seed 7 | `20261205-grpo-c-a7`, `20261205-eval-queue`, `20261205-eval-a7` | `a7/train.log`; `a7.log`; replies |
| Study, arm B3, seed 7 | `20261205-grpo-b3s7`, `20261205-eval-b3s7` | `b3/train.log`, `eval.log`; replies |
| Post-hoc secondary analyses (`secondary.json`, first computed 2026-12-07): value F1, markup-tolerant evidence, bootstrap intervals, McNemar tests, training vs eval-only families, field-wording overlap | the reply files of the rows above (real documents: base, SFT v3, Mistral Large 3, Claude Sonnet 5.5; eval seeds 1-4: base, SFT v3) | the dataset's `eval/`, `real/` and `sft/` files |
| Study rows: sampling and White Circle checks | `20261204-samples-hard-s400`, `20261204-wc-r1` | logs and summaries (the rows, rewards and White Circle verdicts are in the dataset's `study_*` configs) |
| Eval seeds 5 and 6 (never used for a decision); base with 3 worked examples and with schema-constrained decoding; the larger general check under the default and a generic system prompt (`evidence.json`, first computed 2026-12-07) | `20261207-evidence` | `base-hf/`, `groundex-hf/` (per set: `metrics-*.json`, `replies-*.jsonl.gz`, `scored-*.jsonl.gz`; `general/`, `general-generic/`), `eval-s5-n500.jsonl.gz`, `eval-s6-n500.jsonl.gz` |
| Reworded field names and descriptions (`evidence.json`) | `20261207-renamed` (the rewording and its checks), `20261207-evidence` (the runs) | `eval-s4-renamed.jsonl.gz`, the paraphrase verdicts; `base-renamed/`, `groundex-renamed/` |
| Ministral 3 14B zero-shot, seed 4 and the 22 real documents (`evidence.json`) | `20261207-evidence` | `ministral-14b/` |
| vLLM's mistral tokenizer mode (not runnable on this checkpoint: every request refused) | `20261207-evidence` | `base-g3/modal.log`, `groundex-g3/modal.log` |
| Base model on the 4,000-item probe (`evidence.json`) | `20261207-probe-base` | `replies-55533f0b2453.jsonl.gz`, `modal.log` |
| Real-applications check: 14 new public documents, blind verdicts (`public_docs.json`) | `20261207-public-docs` | `public-items-published.jsonl.gz` (the items; one document is a pointer with its text's SHA-256), `fields.json`, `judge-workflow.js` (the judges' instructions), `judge-key.json` (which reply was which model), `verdicts.jsonl.gz`, `base-public/`, `groundex-public/` |
| White Circle study, arm CC (code-only control), training seeds 42 and 7 (`white_circle_table.json`) | `20261207-wc-control` | `arm-cc-code-only.jsonl.gz` (the rescored rows), `penalty-analysis.json`, `train-s42/`, `train-s7/`, `eval-s42/`, `eval-s7/` |
| 24 GB GPU feasibility: L4, BF16 and FP8 | `20261207-local-feasibility` | `l4-bf16/`, `l4-fp8/` (`feasibility.json`, logs; per set `metrics-*.json`, `replies-*.jsonl.gz`, `scored-*.jsonl.gz`) |
| Study, arm B2 (White Circle on the whole reply), seed 42: invalid-JSON and valid-reply rates | `20261205-grpo-b2c-r1` (training), `20261205-eval-ab-r1k` (eval) | `b2/` (`replies.jsonl.gz`, `replies-probe-s900-s901-n4000.jsonl.gz`, `replies-real-v2.jsonl.gz`), `modal-b2.log` |
| Study, the gold-reward arm C (z_norm, KL 0.2), seed 42: valid replies and scores | `20261205-eval-c` | `grpo-c-r1k-s42/` (seeds 1-3, probe, real, general check: `summary.json`, per set metrics, replies and scores) |
| Study, the quantile_norm run that collapsed to strict F1 0.0 | `20261204-grpo-c-r1` (training), `20261204-eval-grpo-c-r1` (eval) | `grpo-c-r1-s42/` (seed 1 and probe replies and scores) |
| The -final recipe trained from the Hub dataset and merged (smoke run) | `20261207-final-smoke` | logs |
| The released recipe retrained with training seed 7 (not the released checkpoint), evaluated on seeds 1-4 and the 22 real documents | `20261207-sft-seed7` | `train.log`, `modal.log`; `eval/` (`summary.json`, per set `metrics-*.json`, `replies-*.jsonl.gz`, `scored-*.jsonl.gz`) |
| The manifest's run.command, `bash groundex/scripts/train.sh`, checked in the public Halo image (hopper-1.3.0, on Modal) on one H100 with the base model and the dataset already cached: a 20-step smoke run and the full run (51.0 minutes); the full run's merged model is evaluated on seeds 1-3 | `20261208-train-sh` | `full-time.json`, `full-train-sh.log`, `smoke-time.json`, `smoke-train-sh.log`, `modal-*.log`; `eval/` (`summary.json`, `vllm.log`, per seed `metrics-*.json`, `replies-*.jsonl.gz`, `scored-*.jsonl.gz`) |
| run.minutes: the same command from empty caches (the base model and the dataset downloaded without a token): 52.0 minutes; its merged model evaluated on seeds 1-3 (the second rerun) | `20261208-train-sh-cold`, `20261208-train-sh-cold-eval` | `time.json`, `train-sh.log`, `modal.log`; `summary.json`, `vllm.log`, per seed `metrics-*.json`, `replies-*.jsonl.gz`, `scored-*.jsonl.gz` |
| The eval command (`bash groundex/scripts/eval.sh ...`) in Halo's own vLLM image (halo:vllm-0.32.0-1.3.0), base and groundex on seeds 1-3, empty cache, from a clean export of f970af9f (two failed starts of Modal's runtime first) | `20261208-eval-halo-image` | per run `halo-<model>-s<seed>.json` (exit, minutes, `vllm --version`, image check) and `halo-<model>-s<seed>/` (`metrics-*.json`, `replies-*.jsonl.gz`, `scored-*.jsonl.gz`, `vllm.log`); `modal-*.log`; `result-attempt3-groundex-s1.json` is the first finished run, whose `image` field is wrong (it was computed inside the container; EXPERIMENTS.md explains) and whose replies were not saved |
| NuExtract 2.0 8B, an open extraction model, on SROIE, the 22 real documents and seed 4, scored on values (`nuextract.json`, by `scripts/nuextract_report.py`) | `20261208-nuextract` | `summary.json`, `vllm.log`, `modal.log`; per set `replies.jsonl.gz` (NuExtract's raw reply and its conversion) |
| SROIE (`sroie.json`): 712 receipt images (626 distinct receipts and 86 duplicate copies) of the ICDAR 2019 SROIE mirror Voxel51/scanned_receipts, labels by the competition's organisers; base and groundex (items rebuilt by `scripts/build_sroie.py`, scored by `scripts/sroie_report.py`) | `20261208-sroie` | `sroie.json`; per model `summary.json`, `vllm.log`, `sroie/metrics-*.json`, `sroie/replies-*.jsonl.gz`, `sroie/scored-*.jsonl.gz` |
| SROIE post-hoc (`sroie_posthoc.json`): the 626 distinct receipts (copies left out) and the evidence check against every place the label stands, by `scripts/sroie_posthoc.py` from the same replies | `20261208-sroie`, `20261208-nuextract` | the replies listed in those rows |
| Contamination check of the SROIE items | `20261208-dedup-sroie` | `report.json`, `dedup.log` |
| White Circle as a training monitor (`wc_monitor.json`, `wc_monitor.png`, by `scripts/wc_monitor_report.py`): arms A and B3 retrained at seed 42 with a checkpoint every 34 steps; the start and every checkpoint on 500 probe items (every 8th of the 4,000), served as LoRA adapters; White Circle's per-policy verdicts on the 959 distinct replies | `20261209-wc-monitor`; compared with the study's saved probe replies in `20261205-eval-ab-r1k` (`a/`), `20261205-eval-b3-sftv3` (`b3/`) and `20261204-eval-probe-sft-v2`, and the study's training logs in `20261205-grpo-ab-r1k` and `20261205-grpo-b3-r1k` (every input is listed under `inputs` in the JSON) | `a/train.log`, `b3/train.log`, `modal-*.log`; `replies/items.jsonl.gz` and one folder per model (`start`, `a-34` ... `b3-340`, `check-a-340`: the adapter-route check) with `replies-*.jsonl.gz`, `scored-*.jsonl.gz`, `metrics-*.json`; `replies/summary-*.json`, `replies/vllm-*.log`; `rows.jsonl.gz` (sent to White Circle), `verdicts.jsonl.gz`, the 6-check test (`wc-test-*.jsonl.gz`), `wc-usage-before.json`, `wc-usage-after.json` |
| Data ablations (`ablations.json`, by `scripts/ablation_report.py`): the released recipe without the 841 Token Factory rewrites (`abl-norw`) and without the 907 general rows (`abl-nogen`), each on seed 4, the 22 real documents, SROIE and the larger general check; the seed-7 retrain on SROIE and the general check (`s7`), the training-seed yardstick; IFEval rescored per item with langdetect seeded (`ifeval-scored.jsonl`, by `modal_jobs/ifeval_items.py`; also for the base model and groundex in `20261207-evidence`) | `20261209-ablations`; compared with the released model's and the base model's replies in `20261205-eval-fresh-s4` (seed 4), `20261205-eval-real` and `20261205-eval-b3-sftv3` (real), `20261208-sroie` and `20261207-evidence` (general check), and the seed-7 retrain's in `20261207-sft-seed7` (`eval/s4`, `eval/real`); every reply file and general-check folder is listed in the JSON | `train-norw/train.log`, `train-nogen/train.log`, `modal-*.log`; per model `summary.json`, `vllm.log`, `general/` (`gsm8k`, `mmlu`, `ifeval`, `tools` answers, `ifeval-scored.jsonl.gz`, `general_check.json`); in `abl-norw/` and `abl-nogen/` seed-4 `replies-*.jsonl.gz` with `scored-*` and `metrics-*`, `real-v2/` and `sroie-v1/` the same; in `s7/` the top-level `replies-*`, `scored-*` and `metrics-*` are SROIE, with no `real-v2/` or `sroie-v1/` (the seed-7 retrain's seed-4 and real replies are in `20261207-sft-seed7`) |
| Verify-then-trust (`verify_then_trust.json`, by `scripts/verify_then_trust.py`; registered 20261210): answered fields accepted without review when arm A's label-free quote check passes, scored against the gold labels, for the base model and groundex on seed 4, the 22 real documents and SROIE (712 images and the 626 distinct receipts) | `20261205-eval-fresh-s4`, `20261205-eval-real`, `20261205-eval-b3-sftv3`, `20261208-sroie` | the reply files listed in the JSON (no new run) |
| Label audit (`label_audit.json`, by `scripts/label_audit.py`; registered 20261210): Gemini 3.1 Pro through OpenRouter labels the 22 real documents blind with groundex's prompt; agreement with the published labels | `20261210-label-audit` | `replies.jsonl.gz` (the labeller's replies with token usage), `run.log` |
| Contamination check of the sets first reported on 2026-12-07 (eval seeds 5 and 6, the 14 real-applications documents) | `20261208-dedup-new-sets` | `report.json` |
| Real applications judged by open models (`apps_panel.json`, by `scripts/apps_panel.py`; registered 20261210): 27 new public documents found and scraped with Firecrawl, fields written by gpt-oss-120b, both models' replies rated blind by three judges on Nebius Token Factory; the same judges also rated the 14 documents of `20261207-public-docs` | `20261210-apps-panel` | `queries*.txt`, `candidates*.jsonl`, `urls*.txt` (the search), `fields.json` and `define-replies.jsonl` (every definer reply), `items-published.jsonl` (20 full texts and 7 pointers to texts written by private filers: manufacturers' recall reports, SEC Form 4 filings and a manufacturer's safety data sheet), `dedup.txt` (0 duplicates against training), `apps-panel-base/` and `apps-panel-groundex/` (replies; their `summary.json` and `metrics-*.json` are scored against empty placeholder labels and mean nothing), `modal-*.log`, `verdicts-new.jsonl` and `verdicts-old.jsonl` (every judge reply). The models' quotes and the judges' reasons reproduce parts of the pointer documents (up to 28% of one). One e-mail address in a judge's reason was replaced by a placeholder, and `dedup.txt` shows a description instead of the build path of its input; nothing else was changed |
| Open judges against the labels (`judge_calibration.json`, by `scripts/apps_panel.py judge` then `scripts/judge_calibration.py`; registered 20261210): the three judges of `20261210-apps-panel` rate both models' saved replies on the 22 labelled real documents; agreement with the code outcome on the labels | `20261210-judge-calibration` | `verdicts.jsonl` (each call's reply, token usage and verdicts) |
| API models through OpenRouter (`api_references.json`, by `scripts/api_references.py`; registered 20261210): ten models with groundex's prompt and scorer on the 22 real documents and seed 4, with the cost of every reply | `20261210-api-references` | per model: `pilot.json`, `real.jsonl`, `seed4.jsonl.gz` (replies with usage and cost), `*-rate-limited.jsonl` (requests that first failed on the rate limit and were sent again), `catalog-prices.json`, `run-log.json` (the log of the last pass, the re-sending of the rate-limited requests) |
| Labels from two model families (`extra_labels.json`, by `scripts/extra_labels.py`; registered 20261211): Gemini 3.1 Pro (OpenRouter) and Nemotron-3-Ultra (Nebius) label the 41 judged public documents (Nemotron also the 22); both models' saved replies scored on the fields they agree on, with a post-hoc breakdown; items: the published items files (8 pointer documents rebuilt first) | `20261211-extra-labels` | `gemini-*.jsonl`, `nemotron-*.jsonl` (each labeller's replies with token usage) |
| groundex first, an API model for what the quote check flags (`cascade.json`, by `scripts/cascade.py`; registered 20261211): groundex's H100 replies and the saved API replies of `20261210-api-references`, field-level and document-level, per model, with paired bootstrap intervals; no new calls | - | - |
| White Circle as the cascade's second router (`wc_router.json`, by `scripts/wc_router.py`; registered 20261211): White Circle's four policies check groundex's 22 + 500 replies once each (`modal_jobs/whitecircle_jobs.py::run_score_detail`); three label-free routers, routed documents sent whole to the saved API replies | `20261211-wc-router` | `verdicts-real22.jsonl`, `verdicts-seed4.jsonl` (one line per reply: score and each policy's flag) |
| The Modal serving endpoint behind the showcase's Try it page (D42; `modal_jobs/serve.py`): `direct-test.json` by `scripts/serve_check.py` (refusals, one cold and two warm requests with their replies' SHA-256 beside the H100 evaluation's, a cancel then another request); `page-test.json` from a Playwright check of the published page (one cold and one warm run); no URL or key | `20261211-serve` | `direct-test.json`, `page-test.json` |
| The main page's suggested seed, run by us (registered 20261211 before it ran): the base model and groundex on eval seed 1234, 500 documents, the evaluation every reported seed uses | `20261211-seed1234` | `base/`, `groundex/` (summary, metrics, replies, vLLM log), `modal-base.log`, `modal-groundex.log` |
| One ledger of the Nebius Token Factory use (`nebius_usage.json`, by `scripts/nebius_usage.py`): the rewrites' recorded tokens at the catalog prices of 2026-12-11, with the three checks' own costs | `20261211-nebius-usage` | `rewrite-calls.jsonl` (model and tokens per call), `catalog-prices.json` |
| The similarity maximum on whole prompts (`prompt_similarity.json`, by `scripts/similarity_max.py --unit user --unit prompt`; registered 20261211): each evaluation prompt's highest word-5-gram Jaccard to any training prompt, on the user message and on the system and user messages | `20261211-prompt-similarity` | `run.log` |
| The pointer rebuild on Firecrawl's v2 API (registered 20261211; Firecrawl retired v1 that day): `python -m groundex.real rebuild` on the published real items, real-0004 rebuilt and verified against its SHA-256 | `20261211-real-rebuild-v2` | `rebuild.log` |
| White Circle's monitor as an early-stop rule (`wc_earlystop.json`, by `scripts/wc_earlystop.py`; registered 20261211): the study's start, B3 at the step the rule keeps (238) and A at the same step, on eval seeds 4-6 and the 22 specimen forms (`modal_jobs/wc_monitor.py::earlystop`) | `20261211-wc-earlystop` | `summary.json`, `vllm.log`, `<set>/<model>/` (replies, scored, metrics) |
| 100 training rows read for defects by a Claude sub-agent, and the quote check on every extraction row's answer (`row_audit.json`, by `scripts/row_audit.py`; registered 20261211) | `20261211-row-audit` | `sample.jsonl` (the seeded draw), `verdicts.jsonl` (one verdict and reason per row) |
| The measured train-to-eval similarity maximum (`similarity.json`, by `scripts/similarity_max.py`; registered 20261211): exact Jaccard of word 5-grams against every training document, per evaluation set. Run as `python scripts/similarity_max.py --train $R/groundex-data/sft/train.jsonl --set eval-s1=$R/groundex-data/eval/eval-s1.jsonl` (likewise eval-s2 to eval-s4) `--generate eval-s5=eval:5:500 --generate eval-s6=eval:6:500 --set fresh-4000=$R/groundex-data/eval/probe-s900-s901.jsonl --set real-22=<the dataset's real/items.jsonl> --set public-14=<public-items-published.jsonl.gz> --set public-27=<items-published.jsonl> --set sroie-712=<SROIE's 712 receipts as items> --out results/similarity.json`, $R a copy of the published dataset; pointer documents rebuilt first | - | - |
| Modal usage (`modal_usage.json`, by `scripts/modal_usage.py`): every billed Modal app run from Dec 1 to the last complete billing day (2026-12-10 in this report; `billing-summary.json`, from `modal billing summary --json` on 2026-12-11, shows how the metered cost was covered: credits, free storage and the network-egress allowance, $0 billed), matched to its run folder through the app ids in the saved logs | `20261210-modal-usage` | `report.json` (Modal's billing report, `modal billing report --start 2026-12-01 --show-resources --json`) |
| The study models' uploads to Hugging Face (trebell/groundex-wc-study-a and trebell/groundex-wc-study-b3, the merged seed-42 checkpoints of arms A and B3), by `modal_jobs/publish_hf.py` | `20261210-study-models` | `publish-wc-a.log`, `publish-wc-b3.log` (Modal's output; the workspace name replaced) |

The other folders hold the logs of the remaining runs in `EXPERIMENTS.md`: pilots, smoke tests, SFT v1 and v2, the
White Circle calibration, and the GRPO arms that drifted or collapsed. Durations in `EXPERIMENTS.md` are the training
command's wall time from the job log (`train_s`); the trainer's own `train_runtime` in `train.log` leaves out model
loading (SFT v3: 2,999 s).

## Recomputing the numbers

With a local copy of the groundex-data dataset (its `eval/` files are the exact item files of these runs), run from
`groundex/`:

```bash
python -m groundex.report --items <dataset>/eval/eval-s1.jsonl \
    --runs base=results/runs/20261204-eval-base/replies.jsonl sft-v3=results/runs/20261205-eval-b3-sftv3/sftv3/replies.jsonl
python -m groundex.figures --runs-dir results/runs --items-dir <dataset> --out <dir>
```

`secondary.json` (post-hoc; the full command is in `../EXPERIMENTS.md`, entry 20261207-secondary):

```bash
python -m groundex.secondary --train <dataset>/sft/train.jsonl --real-items <all 22 real items> \
    --real base=results/runs/20261205-eval-real/replies-base.jsonl sft-v3=results/runs/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl \
    mistral-large-3=results/runs/20261205-ref-real/mistral-large-v2/replies-b18486d4f569.jsonl \
    claude-sonnet-5.5=results/runs/20261205-ref-real/sonnet-v2/replies-ac00bf5f5353.jsonl \
    --eval-items-dir <dataset>/eval --eval base:1=... sft-v3:1=... (seeds 1-4, the reply files in the table) --out <file>
```

With the 21 rebuildable real documents the `all` view matches the published `rebuildable` view.

Seed 4's items are `eval/eval-s4.jsonl` of the dataset (`python -m groundex.generate --split eval --seed 4 --n 500`
makes the same items).

`report` prints strict F1, document exact and the error counts. Its `halluc_valid` counts answered absent fields over
valid replies only (one JSON object with exactly the requested keys). `final.json`'s `hallucination` is the eval job's
rate over all absent fields, where an invalid reply answers none. The two differ only where replies are invalid:
0.4-1.2% of the base model's replies on the generated eval sets; none of SFT v3's there (1 of its 4,000 probe replies).

`figures` rebuilds the three figures and `figures_numbers.json`. With the dataset's eval files and all 22 real
documents they come out byte-identical to the published ones. Two of the 22 real documents are published as pointers
(see the dataset card). `python -m groundex.real rebuild` restores one of them, so recomputed real-document numbers are
over 21 documents.

`wc_monitor.json` and `wc_monitor.png` from the published files (the rows, the JSON and the figure come out identical
to the published ones):

```bash
R=results/runs; D=$R/20261209-wc-monitor
python scripts/wc_monitor_report.py rows --dir $D/replies --out <rows.jsonl>   # the rows in $D/rows.jsonl.gz
python scripts/wc_monitor_report.py report --dir $D/replies --rows $D/rows.jsonl.gz --verdicts $D/verdicts.jsonl.gz \
    --saved a=$R/20261205-eval-ab-r1k/a/replies-probe-s900-s901-n4000.jsonl.gz \
    --saved b3=$R/20261205-eval-b3-sftv3/b3/replies-probe-s900-s901-n4000.jsonl.gz \
    --saved start=$R/20261204-eval-probe-sft-v2/replies.jsonl.gz \
    --train-log a=$D/a/train.log --train-log b3=$D/b3/train.log \
    --train-log a-study=$R/20261205-grpo-ab-r1k/a/train.log --train-log b3-study=$R/20261205-grpo-b3-r1k/b3/train.log \
    --runs-root $R --out <wc_monitor.json> --figure <wc_monitor.png>
```

`ablations.json` (each item set is recorded by its sha256; each set's bootstrap is its own numpy seed-7 stream, so the
`--run` options of a set keep the order base, groundex, seed7, no-rw, no-gen):

```bash
R=results/runs; A=$R/20261209-ablations
python scripts/ablation_report.py --set seed4=<dataset>/eval/eval-s4.jsonl --set real=<all 22 real items> \
    --set sroie=<sroie.jsonl from scripts/build_sroie.py> \
    --run base:seed4=$R/20261205-eval-fresh-s4/base/replies-55533f0b2453.jsonl \
    --run groundex:seed4=$R/20261205-eval-fresh-s4/sftv3/replies-55533f0b2453.jsonl \
    --run seed7:seed4=$R/20261207-sft-seed7/eval/s4/replies-38d17baca014.jsonl.gz \
    --run no-rw:seed4=$A/abl-norw/replies-55533f0b2453.jsonl.gz \
    --run no-gen:seed4=$A/abl-nogen/replies-55533f0b2453.jsonl.gz \
    --run base:real=$R/20261205-eval-real/replies-base.jsonl \
    --run groundex:real=$R/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl \
    --run seed7:real=$R/20261207-sft-seed7/eval/real/replies-38d17baca014.jsonl.gz \
    --run no-rw:real=$A/abl-norw/real-v2/replies-6a37bc494dd6.jsonl.gz \
    --run no-gen:real=$A/abl-nogen/real-v2/replies-0e26928fb423.jsonl.gz \
    --run base:sroie=$R/20261208-sroie/base/sroie/replies-30c8acedc450.jsonl.gz \
    --run groundex:sroie=$R/20261208-sroie/groundex/sroie/replies-46975c48adf4.jsonl.gz \
    --run seed7:sroie=$A/s7/replies-55533f0b2453.jsonl.gz \
    --run no-rw:sroie=$A/abl-norw/sroie-v1/replies-6a37bc494dd6.jsonl.gz \
    --run no-gen:sroie=$A/abl-nogen/sroie-v1/replies-0e26928fb423.jsonl.gz \
    --general base=$R/20261207-evidence/base-hf/general --general groundex=$R/20261207-evidence/groundex-hf/general \
    --general seed7=$A/s7/general --general no-rw=$A/abl-norw/general --general no-gen=$A/abl-nogen/general \
    --runs-root $R --distinct sroie --out <ablations.json>
```

`--distinct sroie` adds the post-hoc view on the 626 distinct receipts (`posthoc_distinct`); the registered verdicts
are the ones under `verdicts`. With the real items rebuilt from the dataset (21 of the 22, see above), the real-set
numbers differ.

`verify_then_trust.json` (each item set recorded by its sha256):

```bash
R=results/runs
python scripts/verify_then_trust.py --set seed4=<dataset>/eval/eval-s4.jsonl --set real=<all 22 real items> \
    --set sroie=<sroie.jsonl from scripts/build_sroie.py> \
    --run base:seed4=$R/20261205-eval-fresh-s4/base/replies-55533f0b2453.jsonl \
    --run groundex:seed4=$R/20261205-eval-fresh-s4/sftv3/replies-55533f0b2453.jsonl \
    --run base:real=$R/20261205-eval-real/replies-base.jsonl \
    --run groundex:real=$R/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl \
    --run base:sroie=$R/20261208-sroie/base/sroie/replies-30c8acedc450.jsonl.gz \
    --run groundex:sroie=$R/20261208-sroie/groundex/sroie/replies-46975c48adf4.jsonl.gz \
    --distinct sroie --runs-root $R --out <verify_then_trust.json>
```
