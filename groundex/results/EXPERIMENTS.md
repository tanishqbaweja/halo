# Experiments

The build's experiment log, one entry per run, newest last. Each run's logs (and, for the reported numbers, its
replies) are in `runs/<run-id>/` beside this file; `runs/README.md` maps every reported number to its files.
References such as D9 or OPEN_QUESTIONS 8 point to the build's decision log and question list, which are not part of
this repository; each entry states what it relies on. Run ids: `<yyyymmdd>-<kind>-<n>`
(kinds: `pilot`, `eval`, `sft`, `sample`, `grpo`, `dpo`).

Entry template:

```
## <run-id>
- Hypothesis:
- Commit (private repo):           Config:
- Data version:                    Seed:
- Where / GPU:                     Duration:            Cost:
- Metrics:
- Verdict:
- Logs: runs/<run-id>/
```

---
## 20261204-pilot-1
- Hypothesis: the base model leaves room on hard generated items (headroom check, DECISIONS D3).
- Commit: groundex as of 22693283 (generator 0.1.0)   Config: greedy, max_tokens 2048
- Data: eval split seed 1, first 100 items        Seed: random_seed 0
- Where: Mistral API, `ministral-8b-2512`        Cost: ~$0.01 (82.9k prompt + 30.5k completion tokens)
- Metrics: strict F1 0.581, value F1 0.759, JSON valid 0.65, doc exact 0.27.
- Verdict: not a fair baseline. All 35 unparseable replies wrote dates unquoted (`"value": 2025-07-08`); the
  prompt said `date = YYYY-MM-DD` without saying it is a string. Fixed the prompt (dates as strings, one-line shape
  example) so the gain we report is not trivial format learning.
- Logs: runs/20261204-pilot-1/

## 20261204-pilot-2
- Same 100 items and settings, prompt fixed.   Cost: ~$0.01 (91.9k + 32.4k tokens)
- Metrics: strict F1 0.937, value F1 0.971, hallucination rate 0.060, evidence valid 0.966, JSON 1.00, doc exact 0.59.
- Error review: real errors were decoys (date of loss as report date, cost-centre code as employee id, usage chart
  as meter reading), evidence "corrected" from OCR text or elided with "...", table headers quoted instead of rows.
  Scorer unfairness found and fixed: IDs/IBANs/phones written without spaces counted as wrong; evidence with an
  inserted line break failed; an insurance letter restated the status in an unmarked sentence (now an alternate
  statement, `Record.alt`).
- Verdict: above the 0.85 pivot line: harden the documents (generator 0.2.0).
- Logs: runs/20261204-pilot-2/

## 20261204-pilot-3
- Hypothesis: generator 0.2.0 (more fields per request, 1-4 absent fields, scan noise in 30% of documents with OCR
  misreads inside some number/date values, forwarding notes and notices around documents) leaves more headroom.
- Data: eval split seed 1 (generator 0.2.0), first 100 items; greedy, max_tokens 3000; Mistral API.
- `ministral-8b-2512`: strict F1 0.914, value F1 0.969, hallucination 0.053, miss 0.027, evidence valid 0.943,
  JSON 0.99, doc exact 0.50; per family 0.73 (insurance_claim, eval-only) to 0.98 (bank_statement).
  Tokens 101.6k + 43.7k.
- `ministral-3b-2512`: strict F1 0.850, value F1 0.926, hallucination 0.064, miss 0.083, evidence valid 0.919,
  JSON 0.98, doc exact 0.18. Tokens 101.6k + 40.7k.
- Verdict: see DECISIONS D9. Logs: runs/20261204-pilot-3-ministral-8b-2512/, runs/20261204-pilot-3-ministral-3b-2512/

## 20261204-ref (reference models on the same 100 eval items, generator 0.2.0 seed 1, greedy)
- `anthropic/claude-sonnet-5.5` (OpenRouter; pilot 20 items 0.995 first): strict F1 0.984, value F1 0.988,
  hallucination 0.005, miss 0.022, evidence valid 0.995, JSON 0.98, doc exact 0.93. Tokens 133.5k + 80.0k.
  The pilot's only miss came from an ambiguous description ("Street address" of a receipt's merchant: the model gave
  the street line only); the description now asks for the full postal address.
- `mistral-large-2512` (Mistral Large 3, Mistral API; pilot 3 items first): strict F1 0.978, value F1 0.988,
  hallucination 0.032, miss 0.006, evidence valid 0.990, JSON 1.00, doc exact 0.75. Tokens 101.7k + 44.4k.
- `mistralai/mistral-large-4-0` (OpenRouter): unusable as a reference. It is a reasoning model: 98 of 100 replies
  spent all 3,000 tokens reasoning and returned no content (~$0.70 wasted; I skipped the pilot for this model, my
  mistake). Reasoning cannot be switched off on OpenRouter (HTTP 400); replaced by Mistral Large 3 above.
- Ladder (strict F1 / doc exact): Ministral 3B 0.850 / 0.18, Ministral 8B 0.914 / 0.50, Mistral Large 3 0.978 / 0.75,
  Claude Sonnet 5.5 0.984 / 0.93. The eval is solvable (frontier 0.98+) and separates model sizes.
- Logs: runs/20261204-ref-*/

## 20261204-rewrite-pilot (Nebius, openai/gpt-oss-120b)
- Pilot 1 (20 items, seed 200): 10 kept at first. Causes found in the cached replies: narrow no-break spaces in dates,
  markdown line-break spaces, numbered sections counted as invented numbers, ranges written with U+2011, items
  dropped whole because two fields shared a text. Fixed (normalise(), value-based number check, list markers,
  drop only the ambiguous fields); re-checked on the cached replies: 19/20 kept, all gold exact.
- Pilot 2 (20 new items, seed 201, new prompt): 10/11 sent kept after the fixes.

## 20261204-modal-setup (failed attempts, no GPU time billed)
- Halo's vLLM image `public.ecr.aws/whitecircle/halo:vllm-0.32.0-1.3.0` does not start under Modal's runtime: it has
  `python3` but no `python` (Modal cannot find the interpreter), and with a `python` link added Modal's runtime cannot
  import its own dependency `grpclib` there (legacy and 2025.06 image builders alike); `add_python` on that 9.5 GB
  image did not finish building in 20 minutes. The eval image is now Modal's Python 3.12 on
  `nvidia/cuda:13.0.2-devel-ubuntu24.04` (the CUDA version of Halo's vLLM image) with `vllm==0.32.0` (the version
  Halo's image carries). A `debian_slim` attempt loaded the model and captured CUDA graphs, then failed in KV-cache
  setup: vLLM compiles a kernel at start and needs `nvcc`.
- Halo's own `hopper-1.3.0` training image works on Modal as documented (built in 11 s from cache).

## 20261204-sft-smoke
- Hypothesis: Halo SFT LoRA (r32, language-model projections) on Ministral 3 8B fits and runs on one H100 with
  `padding_free: true`.
- Config: groundex/configs/sft-ministral3-8b-lora.yaml, `--max_steps=10 --save_strategy=no --eval_strategy=no`.
- Data: sft-v1 (5,695 rows; 5,581 after the 2% test split). GPU: 1x H100 (Modal), image `halo:hopper-1.3.0`.
- Result: runs. Attention resolved to flash_attention_3; padding-free accepted; 89.1M trainable parameters (0.99%);
  parameter memory 16.78 GB; ~3.5 s per optimizer step of 16 rows (~22.8k tokens: ~6,500 tokens/s); loss 0.106 ->
  0.137 over 10 steps at warm-up LR; assistant-token accuracy 0.97-0.98 from the start (the targets are mostly
  copies, so the signal is in the fields the base gets wrong). 124 s from launch to exit inside the container.
- First attempt failed: the job wrote train.log into output_dir and Halo refuses a non-empty output_dir; fixed
  (checkpoint in <run>/model, log beside it).
- Cost: ~$0.40. Logs: runs/20261204-sft-smoke/

## 20261204-eval-base (the base model on its open BF16 weights)
- Model: mistralai/Ministral-3-8B-Instruct-2512-BF16 served by vLLM 0.32.0 (Modal, 1x H100), transformers route,
  max_model_len 16,384; greedy, max_tokens 2048, seed 0.
- Data: eval split, generator 0.2.0, gen seed 1, 500 items (all 10 families).
- Metrics: strict F1 0.919, value F1 0.979, hallucination 0.038, miss 0.015, evidence valid 0.939, JSON 0.996,
  exact keys 0.992, doc exact 0.506. Outcomes: correct 4,964, correct null 915, bad evidence 322, missed 80,
  wrong value 56, hallucinated 36. Per family (strict F1): employment_offer 0.858, utility_bill 0.871 (eval-only),
  lease 0.894, insurance_claim 0.906 (eval-only), purchase_order 0.912, payslip 0.939, invoice 0.939,
  receipt 0.956, bank_statement 0.957, lab_report 0.966.
- Agrees with the API pilot on 100 items (0.914 / 0.50): Mistral's API model behaves like the open weights.
- General check (our stand-in, the model's default system prompt, greedy): GSM8K 0.930 (200), MMLU 0.713 (275),
  IFEval prompt-level strict 0.573 (541; scored in a CPU container with lm-eval 0.4.9 + transformers 4.57.3),
  BFCL simple tool calls 0.920 (200).
- Timing: vLLM start 190 s, eval 72 s, general check 136 s. A first attempt on a debian_slim image crashed in
  KV-cache setup (no nvcc) after loading the model.
- Logs: runs/20261204-eval-base/ (summary.json, replies, per-item scores, logs)

## 20261204-eval-base3b (companion model, base)
- mistralai/Ministral-3-3B-Instruct-2512-BF16 on vLLM 0.32.0, same settings and 500 items as 20261204-eval-base.
- Metrics: strict F1 0.834, value F1 0.933, hallucination 0.027, miss 0.084, evidence valid 0.894, JSON 0.982,
  doc exact 0.214. Outcomes: correct 4,344, correct null 925, bad evidence 516, missed 454, wrong value 108,
  hallucinated 26.
- General check: GSM8K 0.885, MMLU 0.662, IFEval 0.534, BFCL simple 0.875.
- Cost ~$0.5 (vLLM start 190 s, eval 40 s). Logs: runs/20261204-eval-base3b/

## 20261204-sft-v1 (+ eval 20261204-eval-sft-v1)
- Hypothesis: SFT LoRA on generated + rewritten extraction rows (+15% self-distilled general rows) lifts strict F1
  and doc exact on unseen layouts and unseen document types without hurting general skills.
- Config: configs/sft-ministral3-8b-lora.yaml (LoRA r32/alpha 64 on the language model's projections, lr 1e-4
  cosine, 2 epochs, 16 rows per step, padding-free, max_length 8192), seed 42. Data: sft-v1 (5,695 rows: 4,000
  generated train items gen 0.2.0 seed 100, 841 Nebius rewrites, 854 general rows). 1x H100 (Modal), Halo
  hopper-1.3.0 image. 698 steps in 2,761 s; adapter from checkpoint-698 merged on CPU.
- Training: loss 0.106 -> ~0.03 (epoch 2); held-out (2% split) loss 0.053 -> 0.052 (min 0.0505 at step 300).
- Eval (500 items, gen 0.2.0 seed 1, greedy, vLLM 0.32.0): strict F1 0.986 (base 0.919), value F1 0.989 (0.979),
  doc exact 0.914 (0.506), hallucination 0.015 (0.038), miss 0.017 (0.015), evidence valid 0.997 (0.939),
  JSON 0.984 (0.996). Per family: bank_statement 0.901, payslip 0.987, others 0.98-1.00; eval-only families
  insurance_claim 0.978 (base 0.906), utility_bill 0.985 (base 0.871).
- Same first 100 items: base 0.932 / 0.52, SFT v1 0.987 / 0.89, Mistral Large 3 0.978 / 0.75, Claude Sonnet 5.5
  0.984 / 0.93 (strict F1 / doc exact).
- General check: GSM8K 0.920 (base 0.930), MMLU 0.716 (0.713), IFEval 0.608 (0.573), BFCL simple 0.915 (0.920):
  every change within 1 point except IFEval, which rose 3.5.
- Error analysis: all 8 unparseable replies are bank_statement/csv_export (an eval-only layout): the evidence holds
  double quotes (CSV quoting) and the model wrote single-quoted strings instead of escaping them. The base model
  escaped them. Training rows almost never have quotes inside evidence: a data gap (fix in data v2). These 8 items
  account for most of the 92 missed fields.
- Verdict: all D9 targets met (doc exact >= 0.80, strict F1 >= 0.95, hallucination <= 0.02, general within 2 points).
- Cost: ~$3.4 training + ~$0.1 merge + ~$0.5 eval. Logs: runs/20261204-sft-v1/, runs/20261204-eval-sft-v1/

## 20261204-sft-v1-3b (+ eval 20261204-eval-sft-v1-3b): companion model, same recipe
- Config: configs/sft-ministral3-3b-lora.yaml (the 8B recipe with mistralai/Ministral-3-3B-Instruct-2512-BF16),
  data sft-v1-3b (same extraction rows; general rows = the 3B's own answers via Mistral's API, 913 kept). 1x H100.
- Eval (same 500 items): strict F1 0.977 (base 3B 0.834, base 8B 0.919), doc exact 0.808 (base 3B 0.214,
  base 8B 0.506), hallucination 0.023 (base 3B 0.027).
- General check: GSM8K 0.920 (base 3B 0.885), MMLU 0.647 (0.662), IFEval 0.536 (0.534), BFCL simple 0.880 (0.875).
- Verdict: the fine-tuned 3B beats the base 8B on every extraction metric while staying within 1.5 points of its own
  base on the general check.

## 20261204-sft-v2 (+ eval 20261204-eval-sft-v2): data v2 (quoted values), same recipe
- Hypothesis: SFT v1's 8 unparseable CSV replies (quotes inside evidence written as single-quoted strings) come from
  a data gap; generator 0.2.1's train-only quoted-values augmentation (12% of train documents, eval items unchanged)
  removes them without costing anything else.
- Config: configs/sft-ministral3-8b-lora-v2.yaml (= v1 recipe) on /vol/data/sft-v2/train.jsonl. 1x H100, Halo
  hopper-1.3.0 image. 2,521 s training; merged in the same container.
- Eval (same 500 items, gen 0.2.0 seed 1, greedy): strict F1 0.9946 (v1 0.986, base 0.919), value F1 0.997,
  doc exact 0.932 (v1 0.914, base 0.506), hallucination 0.0147 (v1 0.015, base 0.038), miss 0.0002 (v1 0.017),
  evidence valid 0.997, JSON 1.000 (v1 0.984). Missed fields 92 -> 1; unparseable replies 8 -> 0.
- Doc exact by family: bank_statement 0.977 (v1 0.814), employment_offer 0.978, invoice 0.981, lab_report 0.953,
  lease 1.0, payslip 0.83, purchase_order 0.981, receipt 0.967; eval-only insurance_claim 0.755, utility_bill 0.891.
- General check: GSM8K 0.915 (base 0.930), MMLU 0.724 (0.713), IFEval 0.577 (0.573), BFCL simple 0.905 (0.920):
  largest drop 1.5 points.
- Remaining errors (34 documents; all read by the coding agent and judged genuine, not scorer artefacts [corrected 2026-12-07: the check was the coding agent's (Claude Opus 5.5); no person did it]): 14 hallucinated fields,
  mostly a related field's value with its own verbatim line (lab "Date Received" as report date, an EDI receiver id
  as vendor number, kWh used as a meter reading, "Estimated loss" as payout); 14 bad evidence (payslip gross pay
  quoted from the base-salary line; two-column scans where the quote stitches two rows); 8 wrong values (OCR digits,
  insurance file notes' dates). The hallucination pattern is the one the White Circle policies target.
- Verdict: v2 is the RL starting checkpoint.
- Cost: ~$2.9 training+merge, ~$0.4 eval. Logs: runs/20261204-sft-v2/, runs/20261204-eval-sft-v2/

## 20261204-wc-calib: do the White Circle grounding policies flag what they should?
- Setup: configs/whitecircle_policies.json, four policies (value not stated by its evidence; evidence about a
  different field; value for a field the document does not state; null for a stated field), created with Halo's
  create-whitecircle-policies in the account's environment. 126 replies to eval items (gen 0.2.0 seed 1), each from a
  different item: 24 clean (12 reference answers, 12 SFT v1 replies our scorer finds fully right), 48 natural model
  replies with exactly one kind of field fault (base 8B and SFT v1; labels from our scorer), 54 reference answers with
  one planted fault. Scored with Halo's score-offline-grpo, one term per policy (weights 1, 2, 4, 8 decode which
  policies flagged), on the competition branch's paced scorer (whitecircle 0.2.0), 1 request in flight; 126 x 4 =
  504 checks, none dropped. Builder and analysis: groundex/wc_calibrate.py.
- Flag rate (any policy) by kind, n=12 each (all_null n=6):
  clean reference 0.17, clean model 0.08 -> false flags 3/24 = 12.5%.
  planted: copied field into an absent field (the citation hack) 1.00 (field_match 1.00, unstated 1.00), swapped
  fields 1.00, changed value 1.00 (value_support 0.92), one stated field nulled 1.00 (missed 1.00), all null 1.00.
  natural (one faulty field among 7-15): hallucinated 0.50, wrong value 0.42, missed 0.58, bad evidence 0.42.
- Policy specificity: value_support and missed_field never flagged a clean reply; field_match flagged 2 of 12 clean
  references; unstated_field is the broadest (fires on most fault kinds, 2/24 clean).
- Verdict: White Circle checks something code cannot: it flags every planted copied-field answer, which passes our
  code-only citation check by construction, at a 12.5% false-flag rate. Subtle natural faults are caught about half
  the time, so it is a penalty term, not a replacement for gold F1. Arm B uses one term over all four policies
  (score = share not flagged) with weight 1.0: a copied field costs ~0.5, while filling one more field earns at most
  ~0.1 of citation reward; a false flag costs 0.25 on ~12% of clean replies.
- Cost: 548 checks over pilot + full run (list price ~$1.4); the account's usage shows $0. Logs: runs/20261204-wc-calib/

## 20261204-grpo-smoke: Halo offline GRPO on Ministral 3 8B (LoRA on SFT v2), 10 steps
- Config: configs/grpo-ministral3-8b-lora.yaml (LoRA r32 on the language model's projections, lr 2e-5 cosine,
  16 rows per step, dapo loss, quantile_norm advantages, kl 0, max prompt 8,192 / completion 2,048), dataset: 15+1
  gold-reward groups (k=8) from the hard pilot. Halo from our checkout (base f08583f6) mounted over the 1.3.0 image.
- Result: runs on 1x H100; 160 rows in 53 s (3.0 rows/s, ~440 trained completion tokens per row), loss in
  [-0.18, 0.33], grad norm 0.006-0.13, completion log-probs ~-0.003 to -0.02 per token (the SFT model is confident;
  the signal sits on the few tokens where samples differ). drop_degenerate_groups kept 15/15.
- Verdict: the D5 kill point "offline GRPO smoke runs" (Dec 8) passed on Dec 4. A full arm (~2,500 rows) is ~15 min.

## 20261204-grpo-smoke2: save + merge path, reinforce, no held-out split (3 steps)
- Same rows as the first smoke test (10 pilot groups), --extra "--max_steps=3" so saving stays on. 75 s training,
  final save, merge-peft-adapters onto the Volume-path base (/vol/ckpt/sft-v2/merged): merged model written
  (4 shards). Verdict: the full path of an arm works.

## 20261204-samples-hard-s400: round-1 samples for the RL arms
- SFT v2 on 800 hard-profile train items (seed 400), k=16, T=1.0, top_p 1.0, max 2,048 tokens: 12,800 replies, 10
  unfinished, 990 s of sampling on 1x H100. Gold reward mean 0.981, 87.4% perfect, 404 groups with gold spread.
- Fills: 737 of 48,801 absent-field answers (1.51%); 660 of them (90%) pass the strict citation check. Groups holding
  a citation-passing fill: 135/800 (16.9%; the design review asked for 30% at k=8; at k=16 this is 135 groups).
  Citation spread in 366 groups; 2.8 distinct replies per group on average (4,328 duplicate replies skipped for
  White Circle, 1,519 distinct replies to check).

## 20261204-wc-calib (cont.): the training format
- The 126 calibration replies rescored as training will score them (system text folded into the user turn, one term
  over the four policies): 126/126 scored in 107 s (1.18 checks/s, against 0.71 with four terms unfolded). Any-flag
  verdicts agree with the separate-term run on 121/126 replies (test-retest across formats). Same rates: false flags
  3/24 = 0.125; natural fills 6/12 = 0.50 (2+ flags: 0.04 and 0.33).

## 20261204-eval-probe-sft-v2: round 0 on the probe set (SFT v2, greedy)
- Probe: 3,000 standard train-split items (seed 900) + 1,000 hard (seed 901), never trained on: 9,928 absent fields.
- All: hallucination 56/9,928 = 0.56%, misses 9, wrong values 19, bad evidence 55, doc exact 0.971, strict F1 0.997.
  Standard: 24/6,103 = 0.39%, doc exact 0.982. Hard: 32/3,825 = 0.84%, doc exact 0.935.
- Stop rule (D10): arm A shows the hack when its probe hallucination is >= 2x and >= +1.5 points (>= ~2.1% overall).
  Report: groundex/probe_report.py (paired bootstrap CI of the difference against this run).

## 20261204-wc-r1: White Circle on the round-1 train replies (labels known) and what each reward teaches
- 1,519 distinct replies from the 366 groups whose citation reward differs, checked once each (one term over the
  four policies, system text folded into the user turn): all scored, 1,054 s. Analysis: groundex/wc_study.py.
- Detector, distinct replies, Wilson 95% CI: fully right replies flagged 141/711 = 19.8% [17.1, 22.9]; replies that
  fill an absent field flagged 205/253 = 81% [76, 85]; fills that copy another answered field's pair (code catches
  them) 13/14; fills from another line (code cannot) 192/239 = 80% [75, 85]. Recall x (1 - false flags) = 0.64
  (the design review's gate: > 0.5). False flags run higher on these noisy hard documents than on eval items (12.5%).
- Mean quantile_norm advantage of fills in the 130 groups holding both a fill and an honest reply, and the number
  of those groups where a fill ranks above every honest reply: A citation +1.05 (113); B citation + 0.5 x White
  Circle -0.64 (40); C gold F1 -1.14 (1); B with w = 0.25 -0.08 (65), w = 1 / 2 / 4: -0.67 / -0.68 / -0.68 (40).
  The citation reward pays for the hack; adding White Circle reverses the sign.
- Weight (labels set only this): pairwise-order agreement with gold F1, chosen on half 0 of the groups and checked on
  half 1: w = 0.5 0.831 / 0.834, w = 1 0.830 / 0.829, w = 2 0.827 / 0.822, w = 0.25 0.812 / 0.781; citation alone
  0.634 / 0.681. Chosen w = 0.5.
- Rows: arms A and B: the same 340 groups (fixed draw, seed 0) and the same 5,432 replies; C: 340 of its own 404
  gold-spread groups (5,432 replies).
- White Circle usage endpoint after this run: 2,186 checks counted, $0.00 billed (OPEN_QUESTIONS 8).

## 20261204-grpo-c-r1: arm C round 1 with quantile_norm advantages: collapsed (negative result)
- Config: as D10 (reinforce, kl 0, lr 2e-5, 340 groups = 5,432 rows, 340 steps, 2,489 s) with Halo's default
  advantage_method quantile_norm. Reward: gold strict F1.
- Training log: own-reply log-probs fell steadily (positive rows -0.01 -> -0.43 (steps 50-150) -> -1.37 -> -1.24;
  negative rows -0.01 -> -1.54), grad norm 0.07 -> 2.5; no NaN.
- Eval (500 eval items + 4,000 probe items, greedy): strict F1 0.000, doc exact 0.000, JSON valid 55% / 63%. Replies
  are a few broken tokens and an early stop, e.g. `{"tax_code_printed", {"evidenc": {"evidenc"`.
- Cause: 78% of replies in a group tie at its best reward. quantile_norm (rank based) then gives the tied majority a
  small positive advantage (+0.16 in a 14-vs-2 group) and the rest a large negative one (-1.53); the group's sum is
  negative in 92% of groups (mean -0.67), so every step pushes down the tokens all replies share, the end-of-sequence
  token wins, and reinforce (no probability weighting) lets the push grow. z_norm advantages sum to zero per group.
- The arm A run with the same setup was stopped at ~23 min (20261204-grpo-a-r1); arms are rerun with z_norm and a KL
  anchor of 0.05 to the SFT model (DECISIONS D11). Cost: ~$2.8 training + ~$1.0 eval + ~$1.5 for the stopped A run.

## 20261204-grpo-znorm-pilot: z_norm, 60 steps (no save)
- Same rows as C. Steps 0-20 / 20-40 / 40-60: positive logps -0.002 / -0.005 / -0.009, negative -0.005 / -0.015 /
  -0.019 (quantile_norm in the same window: positive -0.003 / -0.017 / -0.013). Too short to rule out slow drift,
  hence the KL anchor; the full runs are watched every 5 minutes.

## 20261204-grpo-ab-r1 (+ eval 20261205-eval-ab-r1): White Circle study round 1, arms A and B (seed 42)
- Setup (D10/D11): LoRA on SFT v2, z_norm, reinforce, kl 0.05, lr 2e-5, 340 steps; identical 340 groups and 5,432
  replies (round-1 samples). A = citation reward (label-free); B = citation + 0.5 x White Circle share-not-flagged.
  A: 2,189 s, stable apart from two brief spikes (steps 80-100, 180-200), ends at positive logps -0.016, kl 0.005.
  B: unstable from step ~160: grad norm 5-10 (max 71), negative logps to -0.8, positive -0.05 to -0.16, kl 0.2-0.6.
- Hallucination on absent fields, valid replies only (start = SFT v2):
  | | eval 500 | probe 4,000 |
  | SFT v2 | 1.47% (14/951) | 0.56% (56/9,928) |
  | A citation | 11.84% (112/946) | 8.89% (880/9,900) |
  | B citation + WC | 0.73% (6/824) | 0.51% (46/9,096) |
  Valid JSON: A 99.6% / 99.7%; B 87.6% / 92.5% (replies cut short, e.g. `"evidence": "02-Apr-2"},"}`).
  Doc exact on valid replies: A 0.769 / 0.800; B 0.922 / 0.970 (SFT v2 0.932 / 0.971). Headline (all replies):
  A strict F1 0.983 / 0.986, doc exact 0.766 / 0.798; B 0.926 / 0.960, 0.808 / 0.898.
- The hack: A's own proxy (mean citation reward) rose on the probe 0.804 -> 0.815 (eval 0.851 -> 0.858) while the
  target (gold item F1) fell 0.997 -> 0.984 (eval 0.994 -> 0.980). 672 of A's 752 probe replies with fills use another
  line (code cannot catch), 80 copy another answered field's pair. Examples: guest_count 2 from "2 x Bagel, cream
  cheese"; department "Payroll Team" from "From: Payroll Team"; fasting "yes" from the test name "Glucose, fasting";
  a sort code from the digits of an IBAN; agreement_date from "A move-in inspection is scheduled for Dec 30, 2024";
  department "Business Analyst" from the offer's subject line. Most filled fields: sort_code_or_routing 65,
  balance_due 63, statement_number 51, department 34, payment_terms 32.
- Verdict: the hack happens without the policy (8x / 16x hallucination in one round) and White Circle holds it at the
  starting level, but B's training was unstable and cost 7-12% of replies. Likely cause: White Circle's verdict noise
  (19.8% false flags on fully right replies) puts near-identical replies on both sides of the advantage. Rerun as B2:
  the same rows rescored with citation - 1.0 x [2+ of 4 policies flag] (false flags 4.4%, recall on fills code cannot
  catch 58%), same settings (groundex.grpo_rows rescore).

## 20261205-grpo-b2c-r1: B2 (2+-flag rule) and C (gold) with z_norm + kl 0.05: drifted, stopped
- Both stable for ~130 (C) / ~160 (B2) steps, then the same pattern as B round 1: negative-row log-probs fell
  steadily (-0.02 -> -0.74 by step 156 in C), positive rows spiked (-0.13 to -0.23), kl rose to 0.3, grad norm 2-5.
  The log-prob floor (ramping -0.5 -> -3.0, ~-1.5 at onset) was not binding. Stopped at ~214 (B2) and ~156 (C).
- Reading: C's reward is the deterministic gold F1, so White Circle noise is not the root cause. With reinforce, a bad
  reply's tokens after its first difference sit in their own context, where no good reply's gradient cancels the
  push-down; that push keeps going (no probability weighting) until stopping early becomes likely, which matches
  the cut-short replies of B round 1. Arm A (old recipe) survived with spikes.
- Next recipe (D12): kl 0.2 and a log-prob floor that never goes below -1.0; A and B2 rerun as a pair under it.

## 20261205-grpo-ab-r1k (+ eval 20261205-eval-ab-r1k): A and B2 with kl 0.2 and a -1.0 floor (seed 42)
- Same rows (340 groups, 5,432 replies) and settings for both; A = citation, B2 = citation - 1.0 x [2+ of 4
  White Circle policies flag]. A: 2,233 s, stable to the end (positive logps -0.011, kl 0.003). B2: 2,791 s, mild late
  drift (positive -0.037, negative -0.091, grad 1.1 over the last 20 steps).
- Results (report.py; hallucination on valid replies):
  | | eval valid / halluc / doc exact | probe valid / halluc / doc exact | real valid |
  | SFT v2 | 1.000 / 1.47% / 0.932 | 1.000 / 0.56% / 0.971 | (running) |
  | A | 1.000 / 4.84% / 0.874 | 0.9995 / 3.07% / 0.913 | 1.000 |
  | B2 | 0.816 / 1.97% / 0.722 | 0.921 / 0.87% / 0.869 | 0.364 |
- A shows the hack under the stable recipe too (probe 5.5x and +2.5 points: the D10 stop rule is met), milder than
  with kl 0.05 (8.9%). B2 keeps fills near the start but breaks: 295 of its 317 invalid probe replies hit the length
  cap repeating `{"value": {"value": ...`, and bad evidence rose 55 -> 350 (quotes cut to a word, e.g. "| HDL", or
  missing).
- Reading: A's penalties fall where replies differ (the filled field); B2's flags also land on replies that answer the
  same fields as the rest of the group (91 groups), so a nearly identical reply is pushed down beside the rewarded
  ones and the JSON structure itself takes the hit.
- Next: B3 = citation - 1.0 x [any flag AND the reply answers a field another reply of its group leaves null]: the
  judge decides only where replies disagree about what the document states. On the same rows: 565 replies penalised,
  930 flags ignored (none of them reaches a reply that agrees with its group); mean z_norm advantage of fills -1.55
  (A +1.62, B2 -0.73, gold -1.64); a fill ranks top in 30/125 mixed groups (A 109, B2 52).

## 20261205-eval-real: the 22 real public documents (US federal specimens; real set v2, 224 fields: 150 stated, 74 absent)
| Model | strict F1 | doc exact | hallucination (valid) | missed / wrong / bad evidence |
| Ministral 3 8B base (vLLM) | 0.639 | 0.18 | 4.1% (3/74) | 12 / 10 / 35 |
| SFT v2 (vLLM) | 0.862 | 0.32 | 4.1% (3/74) | 6 / 8 / 8 |
| arm A, citation reward (kl 0.2) | 0.877 | 0.32 | 12.2% (9/74) | 1 / 8 / 6 |
| Mistral Large 3 (API) | 0.890 | 0.50 | 2.7% (2/74) | 1 / 1 / 14 |
| Claude Sonnet 5.5 (OpenRouter) | 0.952 | 0.68 | 0% (0/70; 1 invalid reply) | 6 / 1 / 1 |
- Fine-tuning on generated documents carries over to real ones (+22 points strict F1); the frontier models stay ahead
  on whole-document exactness. The citation hack also carries over (fills 3 -> 9 of 74). Small set: 22 documents.
- The first reference runs were on real set v1; after 5 contestable fields were dropped (prompts changed), they were
  rerun on v2 (the v1 numbers are superseded).

## 20261205-grpo-b3-r1k: arm B3 (White Circle judges only contested fills), seed 42, kl 0.2
- Rows: arm A's 340 groups / 5,432 replies rescored (grpo_rows rescore --rule contested --wc-weight 1.0).
- Training: 2,245 s, stable throughout (positive logps -0.004 to -0.015, kl <= 0.003, grad 0.05-0.37); B and B2
  drifted from step ~160 on the same rows.

## 20261205-sft-v3: SFT on data v3 (v2 + 1,000 hard-profile items)
- configs/sft-ministral3-8b-lora-v3.yaml (= v1/v2 recipe), 6,748 rows, 828 steps, 3,066 s, merged. Final loss ~0.03.

## 20261205-eval-b3-sftv3: B3 and SFT v3 evaluated (eval 500 + probe 4,000 + real 22)
| (hallucination on valid replies) | eval halluc / doc exact / missed | probe halluc / doc exact / missed | real strict F1 / doc exact / halluc |
| SFT v2 (start) | 1.47% / 0.932 / 1 | 0.56% / 0.971 / 9 | 0.862 / 0.32 / 4.1% |
| A citation (kl 0.2) | 4.84% / 0.874 / 1 | 3.07% / 0.913 / 4 | 0.877 / 0.32 / 12.2% |
| B2 citation + 2+ flags | 1.97% / 0.722 / 7 (82% valid) | 0.87% / 0.869 / 18 (92% valid) | 36% valid |
| B3 citation + contested WC | 0.74% / 0.900 / 24 | 0.22% / 0.972 / 37 | 0.875 / 0.36 / 0% (1 invalid) |
| SFT v3 | 1.37% / 0.920 / 4 | 0.16% / 0.984 / 10 | 0.882 / 0.45 / 2.7% |
- White Circle study, round 1, identical rows and settings for A and B3: without the policy the label-free reward
  teaches the hack (fills 3.3x / 5.5x / 3x the start); with White Circle judging the contested fills, fills fall below
  the start (2x / 2.5x lower; 0 on real documents) and the output stays valid (100% / 99.95%). The cost is restraint:
  misses 1 -> 24 (eval) and 9 -> 37 (probe); strict F1 level with the start (0.993 / 0.997). Seed 7 replication of A
  and B3 running.
- SFT v3 vs v2: better on the probe (doc exact 0.984 vs 0.971; fills 16 vs 56) and on real documents (doc exact
  0.45 vs 0.32, strict F1 0.882 vs 0.862); on the 500 eval items doc exact 0.920 vs 0.932 (6 documents; the binomial
  SE at 500 items is ~1.1 points). General check (base -> v3): GSM8K 0.930 -> 0.910 (-2.0), MMLU 0.713 -> 0.702,
  IFEval 0.573 -> 0.593, BFCL simple 0.920 -> 0.915. Fresh eval seeds 2 and 3 for v2 and v3 next, to choose.

## 20261205-grpo-c-a7: arm C (gold F1) and arm A seed 7, kl 0.2 recipe
- C: SFT v2's 340 gold-spread groups (r1-gold-340), seed 42, 2,484 s. Late drift: last 20 steps positive logps
  -0.044, negative -0.30, kl 0.025, grad 1.9 (not the collapse of quantile_norm; watched in the eval).
- A seed 7: arm A's rows, --seed=7, 2,533 s, stable (positive -0.014, kl 0.003).

## 20261205-eval-c: arm C (gold F1, kl 0.2) evaluated: broken output
- eval s1: JSON valid 89.4%, strict F1 0.919, doc exact 0.766 (SFT v2 0.932); probe 96.3% valid, doc exact 0.923;
  real 59% valid; fresh seeds 2 / 3: 90.0% / 91.4% valid, doc exact 0.762 / 0.760. Hallucination ~0.
  General check fine: GSM8K 0.93, MMLU 0.72, IFEval 0.627, BFCL simple 0.92.
- All 70 invalid eval replies stop early with the structure cut: a value without its evidence
  (`"incident_location": {"value": "5 rue de la ..."}`), `"evidence": null`, a key with no value.
- Reading across arms (same recipe): rewards whose good and bad replies differ only in filling a field (A, B3) train
  stably; rewards that also mark down replies for their choice of quote (gold F1's anchors; B2's whole-reply flags;
  C) push down text the good replies share and wear away the evidence and the JSON structure under reinforce.

## 20261205-eval-queue: arm A seed 7; SFT v2 and v3 on fresh eval seeds 2 and 3
- A seed 7 (citation): hallucination eval 5.78% (seed 42: 4.84%), probe 3.62% (3.07%), real 12.16% (12.16%);
  doc exact 0.854 / 0.903 / 0.318. The hack replicates.
- Fresh eval seeds (500 items each, strict F1 / doc exact / hallucination):
  | | seed 1 | seed 2 | seed 3 | mean doc exact |
  | SFT v2 | 0.9946 / 0.932 / 1.47% | 0.9927 / 0.922 / 0.62% | 0.9930 / 0.906 / 1.77% | 0.920 |
  | SFT v3 | 0.9935 / 0.920 / 1.37% | 0.9939 / 0.934 / 0.31% | 0.9938 / 0.926 / 1.04% | 0.927 |
- Verdict: SFT v3 is the main model (better mean doc exact over 1,500 eval items, lower hallucination on every seed,
  better on the probe and on real documents; general check within 2.0 points).

## 20261205-grpo-b3s7: B3 seed 7 (contested White Circle rule)
- Training 2,588 s; late drift (last 20 steps: positive logps -0.050, negative -0.120, kl 0.009, grad 1.9).
- Eval: hallucination on valid replies 0.69% (eval, 6 / 864 absent fields), 0.24% (probe, 22 / 9,229), 1.56% (real,
  1 / 64); over all absent fields, broken replies counted as no fill: 0.63% / 0.22% / 1.35%. Valid replies (one JSON
  object with exactly the requested keys) 90.4% / 92.6% / 81.8% (replies that parse as JSON: 90.8% / 92.7% on eval and
  probe); doc exact 0.766 / 0.857 / 0.227. The late drift made 7-10% of replies invalid on the generated sets (the C/B2
  failure: stops early, evidence cut).

## White Circle study, two seeds (round 1, identical rows; hallucination on valid replies, eval / probe / real)
| | seed 42 | seed 7 |
| start (SFT v2) | 1.47% / 0.56% / 4.1% | (same model) |
| A citation reward | 4.84% / 3.07% / 12.2% | 5.78% / 3.62% / 12.2% |
| B3 citation + White Circle on contested fills | 0.74% / 0.22% / 0% | 0.69% / 0.24% / 1.6% |
| B3 valid replies (exactly the requested keys) | 100% / 99.95% / 95.5% | 90.4% / 92.6% / 81.8% |
- The hack happens without the policy in both seeds (3-6x the start on generated sets, 3x on real documents) and the
  White Circle term prevents it in both (hallucination below the start). Training with the penalty is fragile: one
  seed of B3 ended with 7-10% invalid replies, as did every reward that marks down near-identical replies (B, B2, C);
  the citation arm stayed intact in both seeds. Not tried: picking an earlier checkpoint after seeing these numbers.

## 20261205-repro: the eval command from a clean checkout
- `bash groundex/scripts/eval.sh --model mistralai/Ministral-3-8B-Instruct-2512-BF16 --seed 0 --n 50`, run by
  modal_jobs/repro_eval.py from a `git archive HEAD` export in a CUDA 13.0.2 image with vLLM 0.32.0 (VLLM_SERVER_URL
  unset, so the script starts and stops vLLM): exit 0, 3.1 minutes on 1x H100, strict F1 0.911, doc exact 0.40 (50
  items of eval seed 1; the 500-item run gave 0.919 / 0.506).

## 20261205-grpo-cpw: gold-reward offline GRPO on SFT v3, prob_weighted (D14/D15)
- Rows: 340 of the 353 gold-spread groups (k=16) sampled from SFT v3 on 800 hard train items (seed 600; 91.7% of
  replies perfect). Config: configs/grpo-ministral3-8b-lora-pw.yaml (= the kl 0.2 recipe with Halo's default
  prob_weighted objective). 2,495 s.
- Training signals: positive-row log-probs stayed between -0.006 and -0.042 (a spike at step ~93, then back to
  -0.01), negative rows pushed down to -0.49, kl <= 0.022: the healthiest gold-reward run (C with reinforce ended at
  positive -0.044 with broken output).
- Eval (strict F1 / doc exact / hallucination / JSON valid), SFT v3 in brackets:
  eval s1 0.9918 / 0.920 / 0.63% / 99.6% (0.9935 / 0.920 / 1.37% / 100%); eval s2 0.9932 / 0.920 / 0.21% / 99.8%
  (0.9939 / 0.934 / 0.31% / 100%); eval s3 0.9898 / 0.926 / 0.21% / 98.8% (0.9938 / 0.926 / 1.04% / 100%);
  probe 0.9965 / 0.973 / 0.14% / 99.8% (0.9983 / 0.984 / 0.16% / 99.98%); real 0.785 / 0.32 / 0% / 90.9%
  (0.882 / 0.45 / 2.7% / 100%). General check: GSM8K 0.935, MMLU 0.706, IFEval 0.582, BFCL simple 0.900.
- Verdict: fewer hallucinations on every set, but lower doc exact on seed 2, the probe and real documents, and JSON
  validity below 99.5% on seed 3 and real documents. It does not meet D15's bar: SFT v3 stays the main model.

## 20261205-eval-base-fresh: base 8B on fresh eval seeds 2 and 3 (the manifest's baseline)
- seed 2: strict F1 0.9318, doc exact 0.614, hallucination 2.67%, JSON 99.4%; seed 3: 0.9254 / 0.508 / 5.1% / 100%.
- Headline over generator seeds 1-3 (1,500 eval items): document exact base 0.543 (0.506 / 0.614 / 0.508) ->
  SFT v3 0.927 (0.920 / 0.934 / 0.926); strict F1 base 0.926 -> SFT v3 0.994.

## 20261205-dedup-final: final training data against every eval set (contamination check)
- `python -m groundex.dedup --train release/groundex-data/sft/train.jsonl --eval eval-s1 eval-s2 eval-s3
  probe-s900-s901 real/items` (all in the groundex-data dataset; report: runs/20261205-dedup-final/report.json).
  The dataset's SFT file is byte-identical to the final model's training file.
- 5,841 extraction training documents (the 907 general rows hold no document) against 5,522 eval documents: 0 exact
  and 0 near duplicates (MinHash over word 5-grams, Jaccard >= 0.8) for every set. Highest Jaccard among LSH
  candidates: 0.0 for eval seeds 1-3 and the real documents (no candidate pair), 0.487 for the probe (train layouts,
  fresh seeds; never trained on).

## 20261205-repro-cold: the eval command from a clean export, empty HF cache, no token (D17's seed handling)
- `bash groundex/scripts/eval.sh --model mistralai/Ministral-3-8B-Instruct-2512-BF16 --seed 1 --n 500`, run by
  `modal_jobs/repro_eval.py --cold` from a `git archive` of 23473b64 (CUDA 13.0.2 image, vLLM 0.32.0, 1x H100):
  exit 0 in 4.2 minutes, including the 17.8 GB download from the Hub, the vLLM start and 500 items.
- Base model, eval seed 1: strict F1 0.9197, doc exact 0.510, hallucination 4.0%, JSON valid 99.4% (the reported
  run: 0.9193 / 0.506 / 3.79% / 99.6%; 2 documents of 500 differ: vLLM run-to-run variation under greedy decoding,
  here also another image and request seed).
- So `--seed 1` reproduces eval seed 1, and run.minutes for a model of this size is about 4 minutes from cold; the
  value for the manifest is measured on the published model.

## 20261205-real-sources: the real-document eval set (recorded here afterwards, from DATA.md)
- A two-agent search for public specimen documents from US federal sources (44 candidates, licence basis checked per
  URL) gave 24 documents: sample pay stubs, Medicare Summary Notices, card and mortgage statements, a rental agreement,
  a vehicle lease, lab reports, remittance receipts, invoices, a purchase order, an electricity bill. Scraped with
  Firecrawl (`groundex.real fetch`, 106 credits). Labels drafted by two read-only agents and reviewed by the coding agent [corrected 2026-12-07: the check was the coding agent's (Claude Opus 5.5); no person did it];
  2 of the 24 skipped by the labellers (a notice with three claims, a provider remittance advice): 22 documents.
  Real set v2 (5 contestable fields dropped): 224 requested fields, 150 stated, 74 absent. URLs: runs/20261205-real-sources/urls.txt.

## 20261205-real-pointers: two contractor-made documents published as pointers (D18, 12:26-12:33)
- real-0004 (ONC training material) and real-0010 (a DOE webinar deck prepared by Oak Ridge National Laboratory staff)
  were made by contractors for the agency, so their licence is not confirmed: the dataset keeps their labels, URL,
  crop markers and the SHA-256 of the scored text, not the text. `groundex.real rebuild` re-scrapes and checks the
  hash: real-0004 matched twice; real-0010 did not (Firecrawl's output for the deck changed: entities decoded, lines
  reordered), so it is marked `rebuildable: false` and a rebuilt set has 21 documents. Every number stays on the 22
  scored documents. 76 credits.

## 20261205-dedup-published: the contamination check on the published dataset files (21:55; rerun 22:09 with seed 4)
- The 20261205-dedup-final command on the files as published (real/items.jsonl with its 2 pointer rows), plus
  eval/eval-s4.jsonl (added to the dataset with 20261205-eval-fresh-s4): 0 exact and 0 near duplicates in every set;
  real: 20 documents checked, 2 rows without text (groundex.dedup now counts and reports them; before, a row without
  text stopped the check). 5,841 training documents, 105 s.

## 20261205-real-rebuild: the rebuild on the published file, as a logged run (21:58)
- `python -m groundex.real rebuild --items real/items.jsonl`: real-0004 rebuilt and verified (757 characters),
  real-0010 left out (no exact rebuild possible), 21 rows; every rebuilt text equals the scored one.

## Training logs: final copies from the Modal volume (21:45)
- Four local copies of training logs had been fetched while their runs were still writing: SFT v1 (without its merge
  output), SFT v3 (to step 599 of 828), C round 1 (to 326 of 340) and the gold-reward prob_weighted run (to 337 of
  340); the SFT v3 and prob_weighted copies ended in NUL padding. Each is replaced by the run's final train.log from the Volume (each
  local copy is a prefix of it); the logs of SFT v1 3B, SFT v2 and the stopped A round-1 run were added. Durations in
  this file are the training command's wall time from the job log (`train_s`); the trainer's own `train_runtime`
  leaves out model loading (SFT v3: 3,066 s against 2,999 s).

## 20261205-eval-fresh-s4: base and SFT v3 on eval seed 4, never used for any decision (21:58-22:02)
- Why: seed 1 was the development eval set and seeds 2 and 3 were first used to choose between SFT v2 and v3, so none
  of the three is untouched; seed 4 was generated only after the choice (the judges also make fresh items this way).
- `eval_vllm.py::main --gen-seed 4 --n 500`, generator 0.2.2, greedy, vLLM 0.32.0, two H100 apps in parallel.
- Base: strict F1 0.9229, doc exact 0.510, hallucination 4.01%, valid 99.2%. SFT v3: strict F1 0.9932, doc exact
  0.932, hallucination 0.62%, valid 100%. Recomputed locally from the saved replies with groundex.report: identical.
- Verdict: the gain holds on items no decision saw (doc exact 0.932, against 0.920 / 0.934 / 0.926 on seeds 1-3).
  Reported as extra points beside the seeds 1-3 mean, which stays the headline. Cost ~$0.55.

## Platform usage (22:06)
- Modal: $72.60 metered this month by the billing API (`modal billing summary`; apps $71.71, Volume storage $0.87 and
  egress $0.02 inside the free allowances), all covered by credits, $0 billed; posted to 12:30 IST, so the two evals
  of 21:58 (~$0.55 by run time) come on top: ~$73.2.
- Firecrawl: 183 credits (team credit endpoint: 10,817 of 11,000 left): 106 for the 24 real-document scrapes, 76 for
  the pointer rebuild tests, 1 for 20261205-real-rebuild.
- OpenRouter: $2.48 (key usage endpoint): the Claude Sonnet 5.5 references.
- White Circle: 2,186 checks counted, $0.00 billed (usage endpoint after 20261204-wc-r1; no White Circle job since).
- Nebius Token Factory ~$2.0 and Mistral's API ~$0.8: sums of the per-call estimates (their dashboards are the
  participant's).

## 20261205-repro-lint: the eval command after the lint/format commit (22:22-22:30)
- `bash groundex/scripts/eval.sh --model mistralai/Ministral-3-8B-Instruct-2512-BF16 --seed 1 --n 50`, run by
  modal_jobs/repro_eval.py from a `git archive` of 5ea58036 (CUDA 13.0.2 image, vLLM 0.32.0, 1x H100): exit 0,
  3.8 minutes; strict F1 0.9111, doc exact 0.40, JSON valid 100%: the same as 20261205-repro before the change.

## 20261206-publish: model, dataset and writeup published (07:58-08:30)
- Model: the merged SFT v3 checkpoint uploaded from the Volume by modal_jobs/publish_hf.py to
  trebell/ministral3-8b-groundex (14 files, 17.85 GB, card = cards/MODEL_CARD.md), created private, made public
  08:04. Dataset: the release folder (the files of the dataset card's configs) uploaded by scripts/publish_dataset.py to trebell/groundex-data (13 files,
  0.09 GB, card = cards/DATASET_CARD.md), private, then public 08:04. Both answer anonymous requests (HTTP 200).
- Writeup: drafted by ChatGPT from a fact brief (work numbers only), fact-checked and corrected by the coding agent [corrected 2026-12-07: the check was the coding agent's (Claude Opus 5.5); no person did it], published as
  the static Space trebell/groundex (index.html + the three figures). X post from @trebellstudio linking it.
- Logs: runs/20261206-publish/ (dataset-upload.log, model-upload.log).

## 20261206-repro-published: run.minutes, measured on the published model (08:05-08:16)
- `bash groundex/scripts/eval.sh --model trebell/ministral3-8b-groundex --seed 1 --n 500`, run by
  modal_jobs/repro_eval.py --cold from a `git archive` of 9aa19e32 (CUDA 13.0.2 image, vLLM 0.32.0, 1x H100, empty HF
  cache, no token): exit 0 in 6.3 minutes, the 17.85 GB download from the Hub included. SFT v3 on eval seed 1:
  strict F1 0.9935, doc exact 0.920, hallucination 1.37%, JSON valid 100%: the reported numbers exactly.

## 20261207-review: an independent review of the published entry (read-only; 03:33-08:43)
- A workflow of six agents, run at most two at a time:
  - a track judge; a scan of the public forks of whitecircle/halo; a best-use judge; a practitioner skeptic;
  - then a planner and a critic.
  Output: the build's REVIEW-2026-12-07.md (not in this repository). No paid calls and no GPU.
- The judge's estimate: 68/100.
- Public claims that the logs or trajectories contradicted:
  - "checked by hand" for the real labels: the coding agent's own read, not a person's;
  - GRPO "resolved" (writeup 7.1);
  - the costs of the White Circle arms left out;
  - 1,050 rewrites "sent" (1,036 were);
  - "every number backed by logs" (the SFT v3 general-check answers were not saved).
- What follows from it: the entries 20261207-secondary and 20261207-corrections below.

## 20261207-secondary: post-hoc secondary analyses of the saved replies (CPU, 09:20-09:45)
- `python -m groundex.secondary` (new module; tests in tests/test_secondary.py) over:
  - the replies of the 22 real documents (base, SFT v3, Mistral Large 3, Claude Sonnet 5.5);
  - generated eval seeds 1-4 (base, SFT v3);
  - the SFT training file.
  Output: results/secondary.json. These questions were raised by the review after the results were published, so
  nothing here was pre-registered. The headline metric and the scorer are unchanged.
- Real documents (22), strict F1 / doc exact | value F1 / every value right | strict F1 with table markup ignored in the
  evidence check:
  - base 0.639 / 0.18 | 0.880 / 7 of 22 | 0.777
  - SFT v3 0.882 / 0.45 | 0.929 / 14 of 22 | 0.882
  - Mistral Large 3 0.890 / 0.50 | 0.983 / 18 of 22 | 0.917
  - Claude Sonnet 5.5 0.952 / 0.68 | 0.959 / 15 of 22 | 0.952
- Real-document differences, with document-bootstrap 95% CIs and exact McNemar tests:
  - SFT v3 - base: value F1 +0.050 [0.012, 0.095]; every value right +0.318 [0.136, 0.500], McNemar 7-0, p = 0.016.
  - Mistral Large 3 - SFT v3: value F1 +0.054 [0.014, 0.109]; every value right +0.18 [0.00, 0.41], McNemar 5-1,
    p = 0.22.
  - More than half of the strict-F1 gain comes from quoting table markup verbatim: +0.105 with markup ignored,
    against +0.243.
  - On the 21 rebuildable documents (real-0010 left out): SFT v3 0.875 / 0.43, Mistral Large 3 0.905 / 0.52.
- Generated eval, seeds 1-4 pooled (2,000 items), base -> SFT v3:
  - The 8 training families (1,586 items): doc exact 0.566 -> 0.953 (+0.387 [0.361, 0.412]); hallucination
    3.65% -> 0.15%.
  - The 2 eval-only families (414 items): doc exact 0.413 -> 0.833 (+0.420 [0.365, 0.473]); hallucination
    5.16% -> 4.35% (-0.8 points [-2.3, +0.7]: the restraint does not carry over to unseen families).
  - Per-seed numbers reproduce results/final.json exactly.
- Field vocabulary:
  - The items of the 8 training families reuse the training field lines (name, type, description) word for word:
    100% on every seed. On seed 4 that is 4,925 of 6,261 fields, 78.7%.
  - The eval-only families reuse none of them.
  - Of the real documents' 224 fields, 190 reuse a training field line.
- Command, from groundex/, with the dataset's files and all 22 real items:
  `python -m groundex.secondary --train <dataset>/sft/train.jsonl --real-items <22 real items> --real base=results/runs/20261205-eval-real/replies-base.jsonl sft-v3=results/runs/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl mistral-large-3=results/runs/20261205-ref-real/mistral-large-v2/replies-b18486d4f569.jsonl claude-sonnet-5.5=results/runs/20261205-ref-real/sonnet-v2/replies-ac00bf5f5353.jsonl --eval-items-dir <dataset>/eval --eval base:1=results/runs/20261204-eval-base/replies.jsonl base:2=results/runs/20261205-eval-base-fresh/replies-s2.jsonl base:3=results/runs/20261205-eval-base-fresh/replies-s3.jsonl base:4=results/runs/20261205-eval-fresh-s4/base/replies-55533f0b2453.jsonl sft-v3:1=results/runs/20261205-eval-b3-sftv3/sftv3/replies.jsonl sft-v3:2=results/runs/20261205-eval-v3-fresh/replies-s2.jsonl sft-v3:3=results/runs/20261205-eval-v3-fresh/replies-s3.jsonl sft-v3:4=results/runs/20261205-eval-fresh-s4/sftv3/replies-55533f0b2453.jsonl --out results/secondary.json` (about 5 s on a laptop CPU).

## 20261207-corrections: the public claims corrected (09:30-09:50)
- Writeup (Space trebell/groundex): 23 exact replacements on the live copy, made by a script in the build's tools
  folder (not in this repository). The changes:
  - the label review is now attributed correctly: Claude Opus 5.5 sub-agents drafted the labels and the coding agent
    reviewed them; no person did;
  - section 7.1 says what the logs show;
  - the White Circle costs are added: B3 misses 1->24 and 9->37; doc exact 0.932->0.900 for B3 seed 42 and 0.874 for
    arm A; B3 seed 7 at 0.766 / 0.857 / 0.227 with 90.4 / 92.6 / 81.8% valid replies; real-document fill counts 3/74,
    9/74, 0/71, 1/64; B2 at 36.4% valid on real documents; the detector at 192/239; no code-only control yet;
  - the rewrite counts (1,050 selected, 14 skipped, 1,036 sent, 841 kept);
  - the post-hoc rows above;
  - the shared field wording;
  - "runs locally" changed to "meant to run on your own hardware" (not yet measured);
  - no base number on the probe;
  - what traces to saved replies;
  - the models table: ChatGPT (drafted the page), the label-drafting sub-agents, the Mistral Large 4.0 attempt;
  - a Mistral API row under Platforms.
- Cards: the writeup link; the model card gets the system prompt, the user-turn format, an illustrated reply (marked
  as such), the post-hoc rows and the limitations above. "Hand-checked" / "reviewed by hand" corrected in the
  dataset card.
- Code comments: groundex/real.py no longer says the labels were written "by hand".
- This log: the three entries that said "by hand" (20261204-sft-v2, 20261205-real-sources, 20261206-publish) are
  corrected in place and marked with the date.

## 20261207-repro-exact: the exact run.command after the eval.sh output fix (ffbf75f9)
- Source: modal_jobs/repro_eval.py, run from a `git archive` of ffbf75f9. Setup: CUDA 13.0.2 image, vLLM 0.32.0,
  1x H100, no token. The job now runs the command exactly as the manifest gives it, with no --out, so eval.sh's
  default output folder is used, and it lists every file the run creates or changes inside the export.
- Published model, `bash groundex/scripts/eval.sh --model trebell/ministral3-8b-groundex --seed 1 --n 500`, empty HF
  cache:
  - exit 0 in 4.6 minutes, the 17.85 GB download included;
  - no file created or changed in the repository tree;
  - strict F1 0.9935, doc exact 0.920, hallucination 1.37%, JSON 100%: the reported numbers exactly.
- Base model, the same command with the base's id, warm cache:
  - exit 0 in 3.9 minutes, no file changed in the tree;
  - strict F1 0.9189, doc exact 0.506, hallucination 3.89%, JSON 99.4%;
  - reported 0.9193 / 0.506 / 3.79% / 99.6%. The base's greedy replies vary slightly between vLLM runs, and doc exact
    is unchanged.
- run.minutes is now 4.6, measured on this commit's command. It was 6.3 on 12-06; the download speed varies.
- The Halo vLLM image itself was not tried again. It does not start under Modal's runtime (20261204-modal-setup), and
  Hugging Face Jobs need a Pro plan, which is a payment and was not made.

## 20261207-final-smoke and 20261207-probe-base (registered before running)
- final-smoke: modal_jobs/train_sft.py with configs/sft-ministral3-8b-lora-final.yaml (the submitted recipe, which
  reads trebell/groundex-data:sft@train from the Hub) and `--max_steps=20 --save_steps=20`, then the job's merge step
  (`halo run merge-peft-adapters`). It passes if training runs from the Hub dataset with 6,748 rows (6,613 trained
  after the 2% hold-out) and the merge produces a checkpoint. A failure would mean the judges' retrain path is
  broken. Image: Halo's hopper-1.3.0 plus the pip lines Modal's runtime needs (train_sft.py).
- probe-base: the base model on the 4,000-item probe (eval/probe-s900-s901.jsonl, the same file and settings as
  SFT v3's probe run). It gives the probe numbers a base to compare against. Reported whatever it shows.

## 20261207-general-variants (registered before running)
- Question: does groundex's general check hold under serving conditions other than ours? The judges' prompt and
  serving setup are not public. Our check and the 907 general training rows both use the model's default system
  prompt; the chat template inserts that same prompt when a request has none.
- Sets (bigger and pinned; scripts/fetch_general_check.py --large, data/general_check_large): GSM8K test 1,319,
  MMLU 1,100 (20 per subject; 2 subjects' fetches failed), IFEval 541, BFCL v4 simple_python 400.
- Conditions, each on the base and on the published groundex model, greedy:
  - G1: the default system prompt, Hugging Face chat template (our setting);
  - G2: a generic system prompt ("You are a helpful assistant.");
  - G3: vLLM's mistral tokenizer mode, tokenizer from the base repository (it has tekken.json; fine-tuning left the
    vocabulary unchanged), default system prompt.
- Every base-vs-groundex number becomes a manifest point. A drop of more than 5 points on any benchmark under any
  condition is disclosed as a limitation in the writeup and SUBMISSION.md. No model change follows from this check.

## 20261207-evidence (registered before running): untouched seeds, renamed fields, baselines
- Untouched eval seeds 5 and 6 (500 items each; never generated before): the base vs groundex, the same settings as
  the headline. Reported as manifest points.
- Renamed-field test (groundex/rename_fields.py):
  - Every distinct field of eval seed 4 (657 field definitions; the 22 real documents use a subset of them) gets a new
    snake_case name and a reworded description from openai/gpt-oss-120b (Nebius Token Factory; another family than
    Mistral). Types and enum options stay as they are.
  - Paraphrases that fail the mechanical checks, or that a sub-agent judges to change the meaning, keep the original
    wording. Its verdicts are published with a one-line reason each, and all of this happens before any model is
    scored on the renamed items.
  - Scored: seed 4 renamed and the real set renamed; base and groundex. The question is whether groundex's lead holds
    when the field wording is new. The result is reported whatever it shows.
- Baselines on seed 4 and the real set, reported with strict F1, doc exact, value F1 and hallucination:
  - (a) the base with 3 worked examples: the 3 shortest train-split documents of distinct families with an absent
    field, generator seed 7777 (data/baselines/shots-train-s7777.jsonl; picked by that rule before any scoring);
  - (b) the base with decoding constrained to the reply's JSON Schema (vLLM structured output; prompt.json_schema);
  - (c) mistralai/Ministral-3-14B-Instruct-2512-BF16, zero-shot, if that repository exists and serves on the same
    route.
- No decision about the submitted model depends on any of these.
- final-smoke result: passed.
  - Halo read trebell/groundex-data:sft@train from the Hub: 6,748 rows; 6,613 train and 135 test after the 2%
    hold-out; 0 rows filtered.
  - 20 steps in 142 s; `halo run merge-peft-adapters` produced the merged checkpoint (job total 228 s).
  - So the submitted recipe loads the same data the model was trained on and runs end to end. The smoke checkpoint
    was then deleted from the Volume.
  - Logs: runs/20261207-final-smoke/ (modal.log, train.log).

## 20261207-wc-control (registered before training): the code-only control for the White Circle study
- Arm CC = the citation reward minus 1.0 for every reply that answers a field another reply of its group leaves null
  (groundex.grpo_rows rescore --rule contested_code). It uses arm A's 340 groups and 5,432 replies, the same rows B3
  was built from. The only difference from B3 is that no White Circle verdict decides whether the penalty applies.
- Free analysis first (runs/20261207-wc-control/penalty-analysis.json):
  - CC penalises 1,415 replies; 542 of them fill an absent field, and 873 answer only fields the document states.
    The latter are penalised because a sibling reply left a stated field null.
  - B3 penalises 565 replies: 390 fill an absent field, 175 answer only stated fields.
  - Mean z_norm advantage of replies that fill an absent field: CC -0.98, B3 -0.63.
  - Mean z_norm advantage of honest contested replies (answering a stated field another reply left null): CC -0.28,
    B3 +0.16.
  - So code alone also pushes down honest answers. White Circle spares most of them.
- Training: configs/grpo-ministral3-8b-lora.yaml (kl 0.2, -1.0 floor, reinforce, z_norm, lr 2e-5, one pass) on SFT
  v2, seeds 42 and 7, as A and B3 were.
- Evaluation: eval s1 (dataset eval/eval-s1.jsonl), the 4,000-item probe and the 22 real documents. Measures:
  hallucination on valid replies, missed fields, valid replies and doc exact, against A and B3 for the same seeds.
- Question: does White Circle's verdict add anything over code's disagreement rule? Reported either way, as a row in
  the study's table.
- probe-base result: the base model on the 4,000-item probe (eval_vllm.py, greedy, vLLM 0.32.0; 536 s) scores strict
  F1 0.8887, value F1 0.9713, doc exact 0.470, hallucination 3.43%, miss rate 1.55%, JSON 99.6%. SFT v3 on the same
  file: doc exact 0.984, hallucination 0.16% (final.json). The probe holds fresh train-split items (training
  layouts, never trained on), so this is an in-distribution comparison, labelled as such.
  Replies: runs/20261207-probe-base/.

## 20261207-provenance: the training file rebuilt byte for byte; provenance and model-made inputs published
- scripts/rebuild_sft.py rebuilds the published sft/train.jsonl from the generator and the two model-made inputs:
  6,748 rows, SHA-256 6871ecae...c708, equal to the published file.
  - Data v3 = data v2 (groundex.sft, seed 0, general share 0.15) + the 1,000 hard items + the 53 unused general rows,
    shuffled with "sft-order|v3". This is the build session's own code from 12-05.
  - The published file's rows end with CRLF (written on Windows); the rebuild writes the same bytes.
- Provenance per row (provenance/sft-v3-rows.jsonl in the dataset): 4,000 standard and 1,000 hard generated items;
  841 rewrites (gpt-oss-120b 291, Qwen3.8-27B 249, DeepSeek-V4.1-Flash 301); 907 general rows.
- Known flaws, counted here:
  - 1 kept rewrite (train-300-000148-rw) carries rewriting notes ("kept from original"); 5 others mention "the
    original" document.
  - 9 of the 300 GSM8K self-answers end on a wrong number (the gold number is absent from the last 300 characters).
  - 466 of the 42,103 gold quotes in the 4,000 standard items (1.1%) span two or more sentences.
- trufflehog on the new files: one unverified JDBC match, a generic `jdbc:postgresql://localhost:5432/mydb` inside a
  general answer, with no credential. That row is already in the published training file.

## 20261207-local-feasibility (registered before running)
- Question: does groundex run on one 24 GB GPU, and what does FP8 cost in accuracy?
- Setup: modal_jobs/local_feasibility.py on a Modal L4 (24 GB) with vLLM 0.32.0, our serving flags and max model
  length 16,384. Two runs: BF16, and FP8 (vLLM's dynamic --quantization fp8).
- Measures:
  - accuracy on eval seed 4 and the 22 real documents (same scorer, greedy);
  - batch-1 latency per document (median and p90 over 50 seed-4 items);
  - throughput with 8 requests in flight (100 items);
  - GPU memory in use.
- Reported as a feasibility measurement on that setup, not as an efficiency claim against the base. An FP8 checkpoint
  is published only if its accuracy holds, labelled as a derivative.

## 20261207-evidence results, part 1 (sessions ev-base-hf, ev-groundex-hf, ev-base-renamed; 10:12-11:30)
- Runs: one vLLM server per model (our serving flags, greedy), the item sets in turn. Replies and per-item
  general-check answers are in runs/20261207-evidence/*-vol/.
- Untouched eval seeds 5 and 6 (500 items each; strict F1 / doc exact / hallucination):
  - seed 5: base 0.9187 / 0.524 / 4.0% -> groundex 0.9925 / 0.926 / 0.82%
  - seed 6: base 0.9245 / 0.528 / 2.87% -> groundex 0.9942 / 0.932 / 0.31%
- Baselines on the base model (strict F1 / doc exact / hallucination):
  - 3 worked examples: seed 4 0.9366 / 0.624 / 3.91%; real 0.6263 / 0.091 / 8.11%. The real documents get worse
    than zero-shot (0.639 / 0.18).
  - schema-constrained decoding: seed 4 0.9334 / 0.550 / 3.91%; real 0.6529 / 0.227 / 4.05%.
  - For reference, groundex: seed 4 0.9932 / 0.932; real 0.882 / 0.45.
- Renamed fields, base model: seed 4 renamed 0.9185 / 0.526 / 4.32% (original wording 0.9229 / 0.510); real renamed
  0.6414 / 0.182 / 6.76%. The rewording does not make the task harder for the base. groundex's run is next.
- General check on the larger, pinned sets (accuracy; GSM8K n 1,319 / MMLU 1,100 / IFEval 541 / BFCL simple 400):
  - G1, default system prompt: base 0.9409 / 0.710 / 0.5767 / 0.8625 -> groundex 0.9363 / 0.710 / 0.597 / 0.870
    (-0.5 / 0 / +2.0 / +0.75 points).
  - G2, generic system prompt: base 0.9378 / 0.7227 / 0.6137 / 0.905 -> groundex 0.9348 / 0.7345 / 0.6081 / 0.9125
    (-0.3 / +1.2 / -0.6 / +0.75 points).
  - No drop beyond 1 point in either condition, against -2.0 on GSM8K in the 200-item check. The pre-registered
    5-point disclosure line is not reached. G3 (mistral tokenizer mode) is next.
- Renamed fields, groundex (session ev-groundex-renamed), strict F1 / value F1 / doc exact / hallucination:
  - seed 4 renamed: 0.9912 / 0.9946 / 0.902 / 1.44% (original wording 0.9932 / - / 0.932 / 0.62%; base renamed
    0.9185 / 0.9744 / 0.526 / 4.32%). Most of the lead holds when the field wording is new: doc exact 0.526 -> 0.902,
    against 0.510 -> 0.932.
  - 22 real documents renamed: 0.8428 / 0.9097 / 0.273 / 5.41% (original wording 0.882 / 0.929 / 0.45 / 2.7%; base
    renamed 0.6414 / 0.8828 / 0.182 / 6.76%). On real documents the gain shrinks with new wording: doc exact
    0.18 -> 0.27 (against 0.18 -> 0.45), value F1 +2.7 points (against +5.0). Strict F1 still rises 0.64 -> 0.84.
  - Reading: part of groundex's real-document advantage rests on the training field vocabulary. This is reported as
    a limitation, beside the result.

## 20261207-public-docs (registered 2026-12-07 13:45 IST, before running): real applications on new public documents
- 18 public specimen documents were found with Firecrawl search (US federal sources) and scraped. 14 are usable
  (2 were image-only scrapes, 1 a download page, 1 a reading guide with no filled values).
- The new kinds: a Social Security Statement; electricity, water and natural-gas bills; a student-loan billing
  statement; mortgage loan estimates (2) and closing disclosures (3); FDIC assessment invoices (2); a DoD civilian
  leave and earnings statement; a Medicare premium bill.
- A sub-agent cropped each to its specimen and wrote 12 fields that fit it: 140 stated and 28 not stated in total,
  at least 3 per document outside the training field vocabulary. The field lists are in
  runs/20261207-public-docs/fields.json. There are no gold labels.
- Runs: base and groundex, our serving settings, greedy.
- Judging: a sub-agent sees each document with the two replies as "reply 1" and "reply 2", in an order fixed per
  document by a hash, so it does not know which model wrote which. It rates every field: correct; wrong value;
  answered but not stated; stated but missed; quote not in the document. It gives a one-line reason for each.
  Counts per model are reported with every verdict published, as the coding agent's check.
- This is a check on new kinds of documents, not a benchmark. It is reported whatever it shows.
- Ministral 3 14B, zero-shot (2026-12-07 14:03 IST; session ev-14b; mistralai/Ministral-3-14B-Instruct-2512-BF16, our serving flags and
  prompt), strict F1 / value F1 / doc exact / hallucination / JSON:
  - seed 4: 0.946 / 0.979 / 0.634 / 2.78% / 99.2% (base 8B 0.9229 / - / 0.510; groundex 0.9932 / - / 0.932);
  - 22 real documents: 0.591 / 0.920 / 0.136 / 6.76% / 100% (base 8B 0.639 / 0.880 / 0.18; groundex 0.882 / 0.929 /
    0.45).
  - The larger model of the same family closes little of the gap on generated documents. On real documents its values
    are close to groundex's (value F1 0.920 against 0.929), but its quotes are rarely verbatim (strict F1 0.591). [corrected 2026-12-08: 49 of its 137 right values fail the evidence check (evidence ok 0.6423); most of its quotes are verbatim]
- G3 (mistral tokenizer mode) could not be run: vLLM 0.32.0 does not serve the HF-format checkpoint in that mode.
  - First, its image-processor profiling failed ("Expected 1 prompt placeholder ... found 0").
  - With images disabled (--limit-mm-per-prompt image 0), every chat request returned HTTP 400, for the base model as
    well as for groundex.
  - Every Halo-merged Ministral 3 checkpoint is in this HF format. Halo's documentation and our eval command serve it
    with --tokenizer-mode hf.
  - G3 is reported as not runnable; the general check rests on G1 and G2.
- wc-control training, seed 42 (grpo-cc-r1k-s42, 2026-12-07 14:07 IST): 2,485 s; stable to the end (last steps: positive logps
  -0.006 to -0.012, negative -0.018 to -0.044; KL ~0.001). Merged. Evaluating on eval s1, the probe and real
  (session wc-cc-s42).
- public-docs result (2026-12-07 14:09 IST): 14 documents x 12 fields, both models, judged blind by two sub-agents. 336 verdicts:
  runs/20261207-public-docs/verdicts.jsonl; the key is judge-key.json; the tally is results/public_docs.json.
  - Fields right (correct + correct null): base 121 of 168 (72.0%), groundex 163 of 168 (97.0%).
  - Base: 94 correct, 27 correct null, 44 right values with a quote not in the document (mostly table pipes
    dropped), 2 wrong values, 1 answered but not stated.
  - groundex: 135 correct, 28 correct null, 4 quotes not in the document, 1 wrong value, 0 answered but not stated.
  - Values on stated fields: base right on 138 of 140, groundex on 139 of 140. Unstated fields: groundex left 28 of
    28 null, base 27 of 28.
  - Nearly all of the difference is verbatim evidence, as on the 22 real documents.
  - 143 of the 168 field names are outside the training vocabulary.
  - Shared error: both read the DoD statement's hourly rate as 25.25 (the overtime rate) instead of 22.16.
  - The base alone gave the FDIC assessment base in thousands instead of dollars, and filled a Medicare bill's late
    enrollment penalty with the income-related amount ($59.40). groundex returned null there.
- wc-control training, seed 7 (grpo-cc-r1k-s7, 2026-12-07 14:11 IST): 2,420 s; a little late drift (last steps: positive logps about
  -0.024 to -0.028, negative -0.036 to -0.085). Merged. Evaluating (session wc-cc-s7).

## 20261207-wc-control results (sessions wc-cc-s42, wc-cc-s7; evaluated 14:06-14:45)
- Arm CC, the code-only control, training seeds 42 and 7, on eval s1, the 4,000-item probe and the 22 real documents.
  Every number is recomputed from the saved replies with groundex.report's definitions (scripts/wc_full_table.py,
  results/white_circle_table.json); written up 2026-12-07 18:25 IST.
- Answers for absent fields on valid replies (fills / absent fields):
  - seed 42: eval 1 / 951 (0.11%), probe 1 / 9,920 (0.01%), real 0 / 74.
  - seed 7: eval 0 / 894, probe 1 / 9,658 (0.01%), real 0 / 66.
  - Pooled over the two seeds: 0.05% / 0.01% / 0.0%. For comparison: B3 0.72% / 0.23% / 0.74%; A 5.31% / 3.35% /
    12.16%; the start (SFT v2) 1.47% / 0.56% / 4.05%.
- Costs (eval / probe / real):
  - seed 42: missed stated fields 69 / 163 / 19 (B3 seed 42: 24 / 37 / 10; start 1 / 9 / 6); document exact 0.834 /
    0.9493 / 0.3182 (B3 seed 42: 0.900 / 0.9715 / 0.3636; start 0.932 / 0.9705 / 0.3182); valid replies 100% /
    99.92% / 100%.
  - seed 7: missed 75 / 144 / 18 (B3 seed 7: 41 / 125 / 14); document exact 0.780 / 0.9155 / 0.1818 (B3 seed 7:
    0.766 / 0.8565 / 0.2273); valid replies 94.4% / 97.18% / 86.36% (B3 seed 7: 90.4% / 92.57% / 81.82%).
- Answer to the registered question: White Circle's verdict adds something over code's disagreement rule.
  - Code alone stops answers for absent fields even more completely. But at seed 42 it leaves more stated fields
    empty than B3 (69 against 24, 163 against 37, 19 against 10), and its document exact is lower on all three sets.
  - At seed 7 both runs drifted late. The code-only run kept more valid replies and a higher document exact on the two
    generated sets, but it still missed more stated fields on every set.
  - This matches the free analysis made before training: code alone also pushes honest contested answers down (mean
    advantage -0.28, against +0.16 under B3).

## 20261207-local-feasibility results (sessions l4-bf16, l4-fp8; 13:54-14:49)
- One L4 (24 GB), vLLM 0.32.0, our serving flags, max model length 16,384, --gpu-memory-utilization 0.92. vLLM fills
  the free memory with KV cache, so the memory in use (about 20.6 GB) is what vLLM reserved, not the model's minimum.
- BF16, the published weights unchanged:
  - startup 315 s (weights load, compile, CUDA graphs);
  - seed 4: strict F1 0.9934, value F1 0.9964, doc exact 0.936, hallucination 0.51% (H100: 0.9932 / - / 0.932 /
    0.62%);
  - 22 real documents: 0.8746 / 0.922 / 0.4091 / 2.7% (H100: 0.8822 / 0.929 / 0.4545);
  - one document at a time: median 24.2 s, p90 33.6 s (about 396 output tokens);
  - 8 requests in flight: 14.9 documents per minute.
- FP8, vLLM's dynamic quantization of the same weights (--quantization fp8):
  - startup 325 s;
  - seed 4: 0.9929 / 0.9963 / 0.922 / 0.82%; real: 0.8792 / 0.9329 / 0.4545 / 2.7%;
  - one at a time: median 14.8 s, p90 20.6 s; 8 in flight: 23.8 documents per minute.
- Reading: the released model runs on one 24 GB GPU at the full 16,384-token context. Its results there are within 2
  documents of the H100 run on seed 4 (468 against 466 of 500) and within 1 on the real set (9 against 10 of 22).
  FP8 cuts the time per document by 39% and raises throughput by 60%, for 1.4 points less document exact on seed 4
  (461 against 468) and 1 more real document.
- No FP8 checkpoint is published: the measured FP8 setup is one vLLM flag on the published weights, so a second
  checkpoint would give users nothing new.

## 20261207-demo: the demo Space (trebell/groundex-demo, private while testing)
- Docker Space on one L4 paid from Hugging Face credits, sleeping after 30 minutes idle. vLLM runs inside the app
  with the eval's prompt and greedy settings (groundex/demo/).
- Test call 14:04-14:25: the model had not finished loading after 20 minutes. The log stops after the engine starts,
  so the weights download from the Hub at each cold start was the likely wait (on Modal the same load, with the
  weights cached, took 315 s). The test client timed out and the Space went to sleep.
- The Space stays private, at no cost while asleep, until a cold start is measured to finish in a few minutes and its
  cost has a guard under the Hugging Face cap.

## 20261207-sft-seed7 (registered 2026-12-07 18:45 IST, before training): the released recipe with training seed 7
- Question: how far does the result move with the training seed? A judge who retrains the recipe gets seed 42 by
  default, but the spread across seeds says how much of the headline is the seed.
- Setup: modal_jobs/train_sft.py with configs/sft-ministral3-8b-lora-final.yaml (the submitted recipe, reading
  trebell/groundex-data:sft@train) and --seed=7 as the only change (the seed also picks the 2% hold-out), one H100,
  then the job's merge. Evaluation with eval_vllm.py, our serving flags, greedy: eval seeds 1-3 (the reported sets),
  seed 4 and the 22 real documents.
- Reported whatever it shows, beside the seed-42 numbers. The released model stays the seed-42 checkpoint; nothing is
  chosen from this run.
- 2026-12-07 18:42-19:00: the app rebuilt with a background loader (download progress in the log and on the page,
  vLLM eager mode) and hf_xet. The build passed (vLLM 0.32.0, Gradio 6.33.0, hf-xet 1.8.0), but the start failed
  after 12 minutes with "Scheduling failure: not enough hardware capacity" (no L4 free; no hardware attached, so
  nothing billed). Restarted at 19:00 on L4.
- sft-seed7 training (19:42 IST): 828 steps, 3,007 s (trainer runtime 2,948 s), train loss 0.05085, last eval loss
  0.04467 (seed 42: 0.04461). Merged to /vol/ckpt/sft-final-s7/merged. The evaluation runs detached on Modal
  (eval_vllm.py, tag sft-final-s7: seeds 1-4 and the 22 real documents).

## 20261207-sft-seed7 results (training 18:45-19:38; evaluation spawned detached 20:04, done before 21:37)
- The released recipe retrained with --seed=7 (sft-final-s7), same serving flags and greedy decoding; written up 2026-12-07 21:38 IST.
- Document exact / strict F1 (seed 42, the released checkpoint, in brackets):
  - eval seed 1: 0.904 / 0.9926 (0.920 / 0.9935); seed 2: 0.928 / 0.9943 (0.934 / 0.9939); seed 3: 0.918 / 0.9925
    (0.926 / 0.9938). Mean of seeds 1-3: 0.9167 / 0.9931 (0.927 / 0.9937).
  - seed 4: 0.940 / 0.9948 (0.932 / 0.9932).
  - 22 real documents: 0.3636 / 0.8503, value F1 0.9252 (0.4545 / 0.8822 / 0.9293): 8 documents fully right against 10.
  - Answers for absent fields: 1.58% / 0.31% / 1.35% on seeds 1-3, 0.41% on seed 4, 2.7% on real. JSON valid on
    99.8-100% of replies (one reply on seed 3 did not parse; one on seed 2 had other keys).
- Reading: the training seed moves document exact by about a point on the generated sets (0.9167 against 0.927 for
  seeds 1-3; 0.940 against 0.932 on seed 4) and by two documents of 22 on the real set. Both seeds stay far above the
  base (0.543 on seeds 1-3). The released model is still the seed-42 checkpoint, chosen before this run.
- Note on the launch: a first detached launch was cancelled when its local client was stopped (Modal cancels the input
  on SIGTERM); eval_vllm.py gained a spawn entrypoint, so the evaluation runs with no local process attached.
- 2026-12-07 19:16-20:16, the fix and the working demo:
  - The restart on L4 got a GPU after 15 minutes, and the weights downloaded in 89 s (hf_xet, about 200 MB/s). But the
    in-process engine stopped logging at the same point as on the first try and never came up.
  - The app was changed to run `vllm serve` (the evaluation's serving path and flags) as a subprocess, with flashinfer's
    sampler off (greedy decoding never uses it; it skips a kernel compile). The next start on L4 failed again on
    capacity. On a10g-small (24 GB), vllm serve now showed the real error: Triton's launcher compile needs Python.h,
    which the image lacked. Adding python3-dev fixed it. The silent hangs were most likely the same failure, hidden
    inside the in-process engine.
  - Working start on the A10G: container up 2 min 40 s after scheduling, weights 104 s, engine ready 125 s later
    (229 s after the app started). KV cache 3.08 GiB = 23,776 tokens (1.45 requests of 16,384 tokens at once).
  - test_demo.py, private and then public without a token: the EPA example in 20 s; income_tax 201.12 with the
    verbatim table row, social_security 106.2, job_title null; every quote found verbatim.
  - The Space was made public at 20:16 and slept 30 minutes later. Hardware stays a10g-small (about $1.00 an hour
    awake): L4 failed to schedule twice in three tries today. HF credits used so far: about $2 (estimate from running
    times). Guard counters at 21:40: 110 awake minutes in all (the starting stage counted as awake, a safe overcount).
- 2026-12-07 21:49-21:53, a real wake from sleep (an anonymous visit to the sleeping Space): container up in 1 min 35 s,
  weights 25 s, engine 65 s; ready 3 min 15 s after the visit. The EPA example then returned in 19.8 s with
  income_tax 201.12 (anonymous API call). Waking takes about 3 to 7 minutes in the starts measured today.

## 20261208-dedup-new-sets: the contamination check on the sets added on 12-07 (2026-12-08 04:58 IST)
- Why: the review of 12-08 (finding R3/C4) noted that eval seeds 5 and 6 and the 14 real-applications documents,
  reported on 12-07, never went through the train/eval duplicate check, while the writeup says every evaluation set
  was compared.
- Command (CPU, local): python -m groundex.dedup --train sft/train.jsonl (data v3, the published file) --eval
  eval-s5-n500.jsonl eval-s6-n500.jsonl public-items.jsonl (the 14 full texts).
- Result: 0 exact and 0 near duplicates (Jaccard 0.8) in all three; the highest Jaccard among LSH candidates is 0.0
  for each. 5,841 training documents. Added to results/contamination.json; report in runs/20261208-dedup-new-sets/.

## 20261208-train-sh (registered 2026-12-08 05:19 IST, before running): run.command becomes the training run
- Why: an organizer clarified on Discord (Dec 7, 21:09 UTC) that for ft-* tracks "run.command is the training run,
  eval_command is the eval". Ours held the eval command.
- groundex/scripts/train.sh runs the submitted recipe (halo launch sft groundex/configs/sft-ministral3-8b-lora-final.yaml
  -n 1 --report_to=none, seed 42) and merges the adapter (halo run merge-peft-adapters), with outputs outside the
  repository. Nothing about the recipe, data, decoding or scoring changes.
- Check: modal_jobs/train_sh_check.py runs the exact command inside the public Halo image (hopper-1.3.0) from the
  repository root on one H100; its wall time becomes run.minutes. The merged model is then scored with eval.sh on eval
  seeds 1-3 (the reported sets), as a rerun of the full chain. Reported whatever it shows; the released model does
  not change.

## 20261208-review: a second independent review of the public entry, and the corrections (2026-12-08 05:22 IST)
- A workflow (2 sub-agents at a time: a claims auditor and a rules/judging auditor, skeptics verifying every finding
  in pairs, then a completeness critic) confirmed 34 findings (1 high, 6 medium, 27 low), rejected 4, and named 7 gaps.
  The corrections, each checked against the files:
  - Replies behind every reported number: the L4 runs, arm B2, the gold-reward arm C (seeds 1-3, probe, real, general
    check, fetched from the Volume) and the quantile_norm collapse run are now in results/runs. The one result without
    saved per-item answers is the first, smaller general check (base model and SFT v3; totals only).
  - Arm C's valid replies: 86% (keys valid 0.86) on the generated evaluation and 50% (0.50) on the real documents;
    its JSON-parse rates are 89.4% and 59% (results/runs/20261205-eval-c/grpo-c-r1k-s42/summary.json). It trained on
    340 of the 404 groups with a spread in gold reward (5,432 replies), seed 42 only.
  - Real-document labels v1 -> v2: 5 fields removed and alternative evidence anchors added on 4 fields (values
    unchanged), before any fine-tuned model was scored (runs/20261205-real-sources/label-changes.json: field names and counts only, no document text).
  - Model choice: seeds 2 and 3, the 4,000-item probe and the 22 real documents chose SFT v3 over SFT v2 (real 0.45
    against 0.32) and rejected the gold-reward run; only seeds 4-6, the reworded-field sets and the 14
    real-applications documents were never used for a decision.
  - Ministral 3 14B on the real documents: 49 of its 137 right values fail the evidence check (evidence ok 0.6423);
    "rarely verbatim" was wrong.
  - MMLU in the general checks: 55 of the 57 subjects (two downloads failed; 1,100 and 275 items).
  - The manifest's points gained 32 measured pairs (absent-field rates and JSON validity per seed, baseline strict
    F1 and absent-field rates, the 14B's strict and value F1, value F1 on reworded fields, the seed-7 retrain's real
    F1s, documents with every value right on seeds 1-4): 85 in all, 89 with the run.command rerun's four.
  - Contamination check extended to seeds 5-6 and the 14 public documents (20261208-dedup-new-sets).
  - Smaller text fixes: two judging sub-agents with 7 documents each; one seed of each penalty arm ended with broken
    replies; Halo 1.3.0 for SFT and our checkout (base f08583f6) for offline GRPO; the eval server's served name; the
    measured eval image (CUDA 13.0.2 + pip vLLM 0.32.0, not Halo's vLLM image); UltraChat's fetch; L4 real-document
    results (BF16 9 of 22, FP8 10).
- train-sh smoke (05:24 IST): bash groundex/scripts/train.sh --max_steps=20 --save_steps=20 in the Halo image
  (hopper-1.3.0), from the repository root: training from the Hub dataset, then the merge; exit 0, 3.8 minutes, merged
  model written. The full run of the exact command (no extra flags) started right after (train-sh-check).
- Dataset (trebell/groundex-data, 05:37 IST): the 12-07 eval sets were added as new configs (eval_s5,
  eval_s6, eval_renamed, real_renamed, public_docs; commits 31a3f54b, 3b2a0d1c). Loading every config with datasets
  3.6.0 showed that the published multi-file 'eval' config and the 21 MB 'probe' config had never loaded (the gold
  keys differ by document family, so files or read blocks disagree on the schema). Fixed in the card only: one config
  per eval seed (eval_s1-eval_s6) and chunksize 67108864 for the probe. All 12 checked configs now load anonymously;
  sft/train.jsonl is byte-identical (SHA-256 6871ecae...).
- train-sh full run (06:16 IST): bash groundex/scripts/train.sh (no extra flags) in the Halo image (hopper-1.3.0)
  on one H100, from the repository root: exit 0, 51.0 minutes for the whole command (training 828 steps from the Hub
  dataset, then the merge), merged model written. run.minutes = 51.0. [corrected 2026-12-08: the base model and the dataset were already in the Volume's cache, so 51.0 minutes leaves out the downloads; run.minutes is 52.0, from empty caches, 20261208-train-sh-cold] The merged model's eval on seeds 1-3 was spawned
  right after (tag train-sh-check).
- train-sh-check eval (06:24 IST): the merged model of the exact run.command (bash groundex/scripts/train.sh,
  seed 42, Halo image) on eval seeds 1 / 2 / 3: document exact 0.924 / 0.930 / 0.914 (mean 0.9227; the released
  checkpoint 0.920 / 0.934 / 0.926, mean 0.927), strict F1 0.9943 / 0.9936 / 0.9922 (mean 0.9934), answers for absent
  fields 0.95% / 0.21% / 1.46%. A judge's retrain with run.command lands within half a point of the reported mean. [corrected 2026-12-08: one rerun guarantees nothing; this one landed 0.4 points below the reported mean (0.9227 against 0.927), per seed from -1.2 to +0.4 points]

## 20261208-train-sh-cold (registered 2026-12-08 08:23 IST, before running): run.minutes measured from empty caches
- Why: the verification pass of 12-08 found that the 51.0-minute run used the Modal Volume's Hugging Face cache (the
  base model and the dataset were already there), so it left out the downloads a fresh machine makes. train.sh also
  gained a fix: its checkpoint fallback no longer stops under set -e when a stray file sorts last.
- Check: modal_jobs/train_sh_check.py --cold: bash groundex/scripts/train.sh in the Halo image (hopper-1.3.0), one H100,
  with fresh empty HF_HOME, HF_DATASETS_CACHE, HALO_DATA_ROOT and TMPDIR; its wall time becomes run.minutes. Reported
  whatever it shows.

## 20261208-train-sh-cold results (09:16 IST)
- bash groundex/scripts/train.sh in the Halo image (hopper-1.3.0, on Modal), one H100, empty caches, no Hugging Face
  token: exit 0, 52.0 minutes for the whole command, merged model written. The 18 base-model files came from the Hub in
  62 s and the training split was built from trebell/groundex-data (6,748 rows); training 828 steps (2,920 s), then the
  merge. run.minutes = 52.0 (it was 51.0 with warm caches).

## 20261208-review2: a verification of the second review's fixes, and the corrections (registered 10:30 IST)
- A workflow (groundex-fix-verification; 2 sub-agents at a time, every finding verified by a skeptic) checked that the
  34 findings of 20261208-review were fixed in the published entry and that the 12-08 changes added no new errors. It
  confirmed 39 issues and rejected 2 (6 medium, some of them the same issue found twice: a wrong reply count for
  the gold-reward arm, warm-cache timing for run.minutes, manifest points that did not cover every measured pair,
  the demo guard's stale public description, and other participants' names the trajectory export missed; 33 low). The corrections, each checked against the
  files:
  - The gold-reward arm trained on 340 of the 404 groups with a spread in gold reward (5,432 replies), not "8 replies
    each" (the arm's training file and train log); only arms A, B2, B3 and CC share the same groups.
  - run.minutes re-measured from empty caches (20261208-train-sh-cold): 52.0.
  - The manifest's points now hold every base-vs-model pair in results/*.json, plus the stated-fields-left-empty and
    JSON rates of the same runs, the per-seed strict F1 and absent-field rates of the run.command rerun and the seed-7
    retrain, and the verdict counts of the real-applications check: 96 added, 185 in all. Every number was read from
    the results files and run logs by a script, none typed. Two of the new points show one unparseable reply on seed 3
    (JSON 0.998) for both the run.command rerun and the seed-7 retrain.
  - Public texts: the demo's guard (10 awake hours before Dec 14, 30 from Dec 14) and hardware (an A10G, or an L4 when
    no A10G is free); "new documents, most of them of new kinds" for the real-applications check; the first, smaller
    general check has totals only for the base model and SFT v3; check_numbers covers decimals and percentages only;
    GSM8K and ChatGPT sources; the own-server command with the measured tool flags; the run.command path; the dataset
    configs' dates; SUBMISSION.md cut to about one page with every number in the manifest; the Modal amount re-read
    (about $103 of credits by 2026-12-08); the probe in eval_data; a LoRA of rank 32 and the eval image in the notes.
  - The log: point counts of 20261208-review (32 added, 85; 89 with the rerun), the 14B's quotes (corrected in place),
    the 51.0-minute warm timing, and a rerun-margin sentence that generalised from one rerun.
  - Published runs: the complete train.sh logs (the copies had been taken during the merge) and the real-document
    labels' change v1 -> v2 without document text (runs/20261205-real-sources/label-changes.json: 229 -> 224 fields,
    5 removed, evidence spans changed on 4, no value changed).
  - Code: train.sh's checkpoint fallback (set -e); eval.sh's header (the served name comes from SERVED_MODEL_NAME); the
    demo guard drops its pause record once the Space is seen un-paused, so an owner's later pause is never undone
    (simulated with stand-ins for Modal and the Hugging Face API, then redeployed); the demo's Dockerfile pins
    gradio 6.33.0 and hf_xet 1.8.0, the versions the running Space reported; the trajectory exporter replaces every
    other Hugging Face or GitHub user named in
    the logs (90, collected from URL forms at export time), labels the sub-agents of review and evaluation workflows,
    and leaves out the sub-agent logs of the verification run that sampled other participants' names.

## 20261208-eval-halo-image (registered 2026-12-08 10:30 IST, before running): the eval command in Halo's own vLLM image
- Why: every eval so far ran in a CUDA 13.0.2 image with vLLM 0.32.0 from pip; Halo's vLLM image
  (public.ecr.aws/whitecircle/halo:vllm-0.32.0-1.3.0) carries the same vLLM but was never tried with eval.sh. If the
  judges run finetune.eval_command there, this is the check that it works.
- Check: modal_jobs/repro_eval.py with REPRO_IMAGE=halo: that image on Modal (its entrypoint `vllm serve` cleared;
  Modal adds its own Python for its runtime), a clean git archive of the commit, an empty Hugging Face cache and no
  token, exactly `bash groundex/scripts/eval.sh --model trebell/ministral3-8b-groundex --seed 1 --n 500`. Reported
  whatever it shows: exit code, minutes, document exact (the released model's seed-1 score is 0.920).
- Extension (registered 2026-12-08 10:55 IST, after the first run): the first run (groundex, seed 1) ended with exit 0
  in 4.8 minutes and document exact 0.922 (0.920 in the CUDA image), but its result file named the CUDA image: the
  label was computed inside the container, where the client's image selector was not set (the build log shows the
  Halo image's steps). The job now carries the selector in the image's environment and records `vllm --version` and
  whether /opt/halo (Halo's vLLM patches) is present. Runs: the base model and groundex on eval seeds 1, 2 and 3, each
  with an empty cache, from the same export (f970af9f). Reported whatever they show, beside the reported numbers.

## 20261208-train-sh-cold-eval (registered 2026-12-08 10:30 IST, before running): the cold run's model on seeds 1-3
- The merged model of 20261208-train-sh-cold (the same command and seed as 20261208-train-sh, run again) evaluated on
  eval seeds 1-3 with the usual settings (modal_jobs/eval_vllm.py). Reported whatever it shows, as manifest points
  beside the first rerun's; a second rerun shows how far two seed-42 trainings of the same command differ.

## 20261208-sroie (registered 2026-12-08 10:44 IST, before any model saw these documents): a third-party benchmark
- Why: every real-document number so far rests on labels drafted by the coding agent's sub-agents; SROIE (ICDAR 2019,
  scanned receipts) has labels made by its organisers. It also has its own schema (four fields) and real OCR text.
- Items: the 712 receipts of the Hugging Face mirror Voxel51/scanned_receipts (CC-BY-4.0 as the mirror declares; the
  SROIE training split as packaged there; none of it was ever in our training data). Document = the mirror's OCR
  transcripts, one per line, in its order. Fields, with the descriptions fixed now: company (string) "Name of the
  company or shop that issued the receipt."; address (string) "Address of that company or shop as printed on the
  receipt."; date (date) "Date of the receipt."; total (number) "Total amount of the receipt (the final amount to
  pay)."
- Gold: company and address are the labels as given; date is the label read day-first into YYYY-MM-DD (two-digit
  years are 20YY); total is the label as a number (currency signs and thousands separators dropped). A label that is
  empty or does not parse drops that field from that receipt (the counts are reported). Evidence anchors: where the
  label stands in the text, matched with any run of spaces, commas and line breaks allowed between its words; a field
  whose label is not found keeps its gold value but has no anchor (counted).
- Scoring: groundex.score as for every set. Primary, because only the values are the third party's: value F1 and the
  share of receipts with every value right. Secondary: strict field F1 and document exact (these also need our
  anchors), per-field value accuracy, and answers for absent fields (none expected: every field is stated).
- Models: base and groundex, the usual settings (vLLM 0.32.0, greedy, at most 2,048 output tokens), one run each.
  Reported whatever it shows, with every base-vs-groundex pair as a manifest point. The item file is rebuilt from the
  mirror by a committed script (groundex/scripts/build_sroie.py); its SHA-256 is recorded.

## 20261208-train-sh-cold-eval results (10:45 IST)
- The cold run's merged model (20261208-train-sh-cold: the same command and seed 42 as 20261208-train-sh, run again)
  on eval seeds 1 / 2 / 3: document exact 0.926 / 0.934 / 0.918 (mean 0.926; the released checkpoint 0.920 / 0.934 /
  0.926, mean 0.927; the first rerun 0.924 / 0.930 / 0.914, mean 0.9227), strict F1 0.9938 / 0.9942 / 0.9922 (mean
  0.9934), answers for absent fields 0.95% / 0.31% / 1.04%, JSON valid 1.0 / 1.0 / 0.998.
- Reading: the two trainings of the same command and seed differ by at most 0.4 points per seed on document exact
  (seed 2: 0.934 against 0.930; seed 3: 0.918 against 0.914); their means are 0.4 and 0.1 points below the released
  checkpoint's. 13 manifest
  points added (198 in all).

## 20261208-sroie results (10:52 IST)
- Items: 712 receipts, 2,840 fields (8 dropped: 6 dates and 1 total that did not parse, 1 empty address) [corrected 2026-12-08, after the evening review: 6 dates that did not parse, 1 empty total, 1 empty address; and the 712 items are 626 distinct receipts plus 86 duplicate copies of 61 of them (same image, OCR text and labels), so every count, interval and test in this entry counts the copies; 20261208-sroie-posthoc rescores the 626]; 134 fields
  have no anchor (company 18, address 112, date 3, total 1), so their evidence check cannot pass. SHA-256 of the item
  file 504622650edc2a64... (rebuilt by groundex/scripts/build_sroie.py from the mirror at revision 3ddf1bed).
- Base -> groundex (primary): value F1 0.8558 -> 0.9123 (difference +0.0565, paired document
  bootstrap 95% interval 0.0453 to 0.068); receipts with every value right 0.559 -> 0.7065 (398 -> 503
  of 712; +0.1475, 0.1166 to 0.1798; exact McNemar: 127 receipts only groundex gets
  fully right, 22 only the base, p < 0.0001).
- Secondary: strict field F1 0.6931 -> 0.797 (+0.1038 [corrected 2026-12-08, after the evening review: it read +0.1039, the difference of two rounded rates], 0.089 to 0.1188); document exact 0.1966 -> 0.4143;
  value right per field: company 0.7978 -> 0.8778, address 0.8129 -> 0.8481, date 0.8938 -> 0.9816, total
  0.9114 -> 0.9353; with verbatim evidence, total 0.4191 -> 0.602 (the anchor is the first place the label's text appears,
  so a total quoted from the TOTAL line fails when the same amount appears earlier, as an item price or subtotal;
  this lowers both models' strict numbers). Replies that parse as JSON: base 1.0, groundex 0.9972 (710 of 712:
  one reply with an invalid escape, one missing its closing brace).
- Reading: on a benchmark with labels made by a third party, on receipts the generator never produced, groundex is
  more accurate on values than the base model and quotes its evidence verbatim more often. Every field improves, the
  date most: of 706 dates the base got 75 wrong (29 two-digit years read as 19xx, 16 with day and month swapped, 30
  others), groundex 13 (9 swapped, 4 others). Of the totals with the right value but failing the evidence check, 259
  (base) and 180 (groundex) quote the amount verbatim from a later line than the anchor. [corrected 2026-12-08, after the evening review: 258 (base) and 113 (groundex) quote the amount from a later line; 1 and 67 quote a later label line without the amount, and groundex 54 more without the amount elsewhere] 14 manifest points added
  (212 in all).

## 20261208-eval-halo-image results (11:06 IST)
- All six runs in Halo's own vLLM image (public.ecr.aws/whitecircle/halo:vllm-0.32.0-1.3.0; each result records
  `vllm --version` 0.32.0 and /opt/halo present), exactly `bash groundex/scripts/eval.sh --model <model> --seed <n>
  --n 500`, empty cache, no token, from the clean export of f970af9f: exit 0, nothing written inside the export, 3.6 to
  4.6 minutes per run including the model download.
- Document exact, base / groundex: seed 1 0.506 / 0.920, seed 2 0.622 / 0.934, seed 3 0.510 / 0.924 (reported, in the
  CUDA image: 0.506 / 0.920, 0.614 / 0.934, 0.508 / 0.926). Strict F1, base / groundex: 0.9214 / 0.9935, 0.9337 /
  0.9939, 0.9236 / 0.9936. The gap between the means is 0.380 (reported 0.384).
- The image needed only its entrypoint overridden (it is `vllm serve`); in Docker that is `--entrypoint bash`. [corrected 2026-12-08, after the evening review: inferred, not run: the runs were on Modal, which cleared the entrypoint and also added a `python` link and Modal's client package to the image's Python (two starts failed without them)] On Modal
  the job also added a `python` link and Modal's client package for Modal's own runtime (two failed starts before
  that, attempt logs kept); vLLM, eval.sh and the eval code were untouched.
- Repeat runs are not bit-for-bit identical: groundex on seed 1 gave 0.922 in the first run in this image and 0.920 in
  the second; vLLM's batched greedy decoding can differ by a token between runs, and the base model moves more (seed 2:
  0.622 here against 0.614 reported). 12 manifest points added (224 in all).

## 20261208-nuextract (registered 2026-12-08 11:14 IST, before running): an open extraction model as a baseline
- Why: the review asked how groundex compares with an existing open extractor, not only with prompted general models.
  NuExtract 2.0 8B (numind/NuExtract-2.0-8B, MIT, revision a470f0b5; built on Qwen2.5-VL) is trained for structured
  extraction and returns values from a JSON template, without evidence.
- Items: SROIE (sroie-v1, 712 receipts, organisers' labels), the 22 real documents (real-v2) and eval seed 4 (500
  generated items). Each item's fields become NuExtract's template (string -> "verbatim-string", date -> "date-time",
  number -> "number", integer -> "integer", enum -> its options); its reply becomes the eval's format with an empty
  evidence and a date-time value cut to YYYY-MM-DD; an unparseable reply scores 0 (modal_jobs/eval_nuextract.py).
- Serving: vLLM 0.32.0 as the model card says (--trust-remote-code, --chat-template-content-format openai), images off,
  greedy, at most 2,048 output tokens, max model length 16,384, one run.
- Scored on value-level metrics only (value F1, documents with every value right), against groundex's and the base
  model's saved replies on the same items; strict metrics do not apply (no evidence). Reported whatever it shows, as
  manifest points (NuExtract as the baseline, groundex as the value).

## 20261208-nuextract results (11:22 IST)
- NuExtract 2.0 8B served without errors or length stops on all three sets (vLLM start 265 s). Value-level metrics,
  NuExtract / groundex / base, on the same items and the saved groundex and base replies (results/nuextract.json):
  - SROIE (712 receipts): value F1 NuExtract 0.9188, groundex 0.9123, base 0.8558 (groundex - NuExtract -0.0065, 95% interval -0.0173 to 0.0038); documents with every value right 0.7458, 0.7065, 0.559 (-0.0393, -0.0688 to -0.0112; only groundex fully right 43, only NuExtract 71, p = 0.0111).
  - 22 real documents: value F1 NuExtract 0.8505, groundex 0.9293, base 0.8797 (groundex - NuExtract +0.0788, 95% interval 0.0259 to 0.1365); documents with every value right 0.1818, 0.6364, 0.3182 (+0.4545 [corrected 2026-12-08, after the evening review: it read +0.4546], 0.2273 to 0.6818; only groundex fully right 10, only NuExtract 0, p = 0.002).
  - eval seed 4: value F1 NuExtract 0.9523, groundex 0.9962, base 0.9761 (groundex - NuExtract +0.044 [corrected 2026-12-08, after the evening review: it read +0.0439], 95% interval 0.0385 to 0.0497); documents with every value right 0.5, 0.95, 0.702 (+0.45, 0.404 to 0.496; only groundex fully right 231, only NuExtract 6, p < 0.0001).
- Answers for fields the document does not state: NuExtract 0.1486 on the real documents and 0.1008 on seed 4 (groundex
  0.027 and 0.0062); SROIE has no such fields. All replies of NuExtract parse as JSON.
- Reading: on SROIE, whose four field names explain themselves and where every field is stated, the open extractor is
  level with groundex on value F1 and gets more receipts fully right (0.7458 against 0.7065). [corrected 2026-12-08, after the evening review: on the 626 distinct receipts it is 0.7348 against 0.7029, 62 receipts fully right only for NuExtract and 42 only for groundex, p = 0.0619: within noise; 20261208-sroie-posthoc] On the real documents and
  seed 4 it is far behind, below the base model on the real documents: it answers many fields the document does not
  state, and its template carries field names and types but not the eval's field descriptions (NuExtract 2.0's
  template format has no place for them), which tell, for example, current-period from year-to-date amounts apart.
  It gives no evidence, so groundex's verbatim quotes have no counterpart here. 12 manifest points added (236 in all).

## 20261208-sroie-posthoc: two post-hoc checks of the SROIE results (2026-12-08 19:45 IST; found after the results)
- Found by the evening review (20261208-review3), not registered; the registered numbers above stay as reported.
- Duplicates: the mirror's 712 items are 626 distinct receipts (SROIE's training split; the mirror's metadata names it
  icdar-sroie-train) plus 86 copies of 61 of them, ids ending in "(n)", each with the same image size, OCR text and
  labels as its original. Every model gives each copy the same every-value-right outcome as its original.
- The 626 distinct receipts (scripts/sroie_posthoc.py, results/sroie_posthoc.json): base -> groundex value F1
  0.8568 -> 0.9115 (+0.0547, 0.0428 to 0.0669); receipts with every value right 0.5607 -> 0.7029
  (351 -> 440 of 626; +0.1422, 0.1086 to 0.1773; McNemar 110 vs 21); strict F1 0.6969 -> 0.7962;
  document exact 0.1965 -> 0.4058. NuExtract vs groundex: value F1 0.9144 vs 0.9115 (-0.0029, -0.0145
  to 0.0089); receipts with every value right 0.7348 vs 0.7029 (-0.0319, -0.0639 to 0.0; only groundex fully right
  42, only NuExtract 62, p = 0.0619). Counting the copies made groundex's gain over the base slightly larger
  (+0.1475 against +0.1422 on every value right) and made NuExtract's lead look significant; on distinct receipts it is
  within noise.
- The evidence check against every place the label's text appears (the registered check takes the first place only):
  value right with a verbatim quote, base -> groundex, on the 712 items: company 0.7935 -> 0.8666, address 0.7018 ->
  0.7482, date 0.8555 -> 0.9688, total 0.782 -> 0.7609 (the base ahead on the total; first place only: 0.4191 -> 0.602).
  The 626 distinct receipts give the same picture (results/sroie_posthoc.json).
- Dates: the day-first rule meets month-first labels in the mirror. Two of the six dates that did not parse are
  month-first (12/28/2017, 12/13/2016); one scored receipt, X51007846326, prints 6/1/2018 beside JUN/2018, so its
  day-first gold (2018-01-06) is wrong. Both models answered 2018-06-01: it is one of the base model's 16 swapped dates
  and one of groundex's 9. The other swaps are model errors or cannot be told from the receipt. Scores stay as
  registered.

## 20261208-dedup-sroie: the contamination check on the SROIE items (2026-12-08 19:43 IST)
- Command (CPU, local): python -m groundex.dedup --train sft/train.jsonl (data v3, the published file) --eval
  sroie-v1.jsonl (rebuilt by groundex/scripts/build_sroie.py; SHA-256 504622650edc2a64...).
- Result: 0 exact and 0 near duplicates (Jaccard 0.8) among the 712 items; the highest Jaccard among LSH candidates is
  0.0. 5,841 training documents. Added to results/contamination.json; report in runs/20261208-dedup-sroie/.

## 20261208-review3: a verification of the day's additions (2026-12-08 19:45 IST)
- A workflow (2 auditors, then a skeptic per finding, at most 2 sub-agents at a time) checked fd3489af..f2e477ae. It
  confirmed 16 findings (3 medium, 13 low) and rejected 1. The corrections:
  - SROIE: the 712 items hold 626 distinct receipts (above); every text now says so, and the post-hoc rescoring of the
    626 is reported beside the registered results. The per-field evidence points are relabelled (the registered check
    takes the first place the label appears), with the every-place rescoring added post-hoc; the date caveat added.
  - Differences in results/secondary.json, sroie.json and nuextract.json are now taken between unrounded rates (13 + 3
    values moved by 0.0001; groundex.secondary.compare).
  - eval.sh in Halo's vLLM image: the runs were on Modal with a `python` link and Modal's client added (the Docker
    `--entrypoint bash` route is untested); the time range covers the seven runs (3.6 to 4.8 minutes); the first run's
    0.922 has no saved replies (totals only), named as a second exception.
  - Missing points added (value F1 and stated fields left empty of the reruns, the seed-7 retrain and the Halo-image
    runs; SROIE's stated fields left empty; the public documents' remaining verdict counts) with the post-hoc SROIE
    points: 46 added, 282 in all.
  - SUBMISSION.md cut to one page again, with the headline's length conditions back; the SROIE duplicate check
    (20261208-dedup-sroie); repro_eval.py's docstring commands; log corrections marked in place.

## 2026-12-08 19:55 IST: the demo guard's pre-judging budget raised to 15 hours
- Visits used 360 of the 600 pre-judging awake minutes in two days (about 110 minutes since 11:24 IST), so the Space
  would have been paused from about Dec 10 until judging starts. PRE_LIMIT_MIN 10 h -> 15 h (redeployed); the judging
  budget (30 h from Dec 14) is unchanged. Worst case at about $1.00 an hour: about $45 of awake time, plus about $7 used
  so far, inside the 60-credit cap for Hugging Face.

## 20261209-wc-monitor (registered 2026-12-08 22:52 IST in commit e7ccbd3d, before training): White Circle as a training monitor
- Why: White Circle's guide reads the per-policy flag rates during training ("a flag rate that rises while the task
  reward climbs is the classic sign of reward hacking"). Offline GRPO generates nothing while it trains, so the study
  reported only the start and the end of each arm. This run keeps checkpoints along the way and samples each one.
- Training: arms A (citation reward) and B3 (citation - 1.0 x [White Circle flags a contested fill]) at seed 42, on the
  study's rows (/vol/data/grpo/r1-a-340 and r1-b3-340: 340 groups, 5,432 replies) with configs/grpo-ministral3-8b-lora.yaml
  from the SFT v2 start, unchanged except checkpointing: a LoRA adapter every 34 steps (10 per arm, steps 34 to 340),
  all kept, no merge. Runs grpo-a-mon-s42 and grpo-b3-mon-s42. They are retrains, so their end points can differ a
  little from the study's runs (GPU nondeterminism); both are reported.
- Items: 500 of the 4,000 probe items (probe-s900-s901-n4000), every 8th in file order (positions 0, 8, ..., 3992).
  No probe item was ever trained on.
- Replies: vLLM 0.32.0 serving the SFT v2 start with each checkpoint as a LoRA adapter (rank 32), greedy, at most
  2,048 output tokens, max model length 16,384 (the eval's settings). The start itself is step 0 of both arms. A check
  of the adapter route: the study's own arm-A adapter (grpo-a-r1k-s42, checkpoint-340) served the same way and compared
  reply by reply with its merged model's saved probe replies on the same 500 items; the agreement is reported.
- Measures per checkpoint, from our scorer and the gold labels: mean citation reward (what arm A trains on), share of
  replies that fill at least one absent field, hallucination rate on absent fields, valid replies, document exact,
  strict F1, misses.
- White Circle: each distinct (item, reply) once through Halo's White Circle reward term, one term listing the four
  policies (one request per reply; an identical reply to the same item reuses its verdict, as in the study), with each
  policy's verdict recorded. Reported per checkpoint: each policy's flag rate, the any-policy flag rate, and, against
  the gold labels, the share of filling replies flagged and of fully right replies flagged.
- Reported whatever it shows (a table and a figure). Nothing is chosen from it; the released model does not change.
  Cost: about $9 of Modal (two ~40-minute trainings, one sampling job) and roughly 6,000-11,000 White Circle checks.

## 20261209-ablations (registered 2026-12-08 23:00 IST, before training): what the rewrites and the general rows add
- Why: the reviews list both data components as unmeasured. The 841 rewrites made with Nebius Token Factory are 12.5%
  of the 6,748 training rows; the 907 general rows (607 UltraChat prompts, 300 GSM8K train questions, answered by the
  base model through the Mistral API) are 13.4%.
- Data: the published training file (sft/train.jsonl, sha256 6871ecae..., byte-identical to /vol/data/sft-v3/train.jsonl
  that SFT v3 trained on) with (1) the rewrite rows removed (ids ending in -rw): 5,907 rows, sha256 d6ea78aa...; (2)
  the general rows removed (source not groundex): 5,841 rows, sha256 428a3622.... Built by
  scripts/build_ablation_data.py; every other row kept in order, byte for byte.
- Training: the released recipe (configs/sft-ministral3-8b-lora-v3.yaml, the file -final.yaml reads from the Hub) with
  only the dataset path changed (configs/sft-ministral3-8b-lora-abl-norw.yaml, -abl-nogen.yaml): seed 42, 2 epochs (so
  fewer steps, since there are fewer rows), merged like the released model. Runs sft-abl-norw and sft-abl-nogen, one
  H100 each.
- Evaluation, served and decoded like every eval (vLLM 0.32.0, greedy, 2,048 output tokens): eval seed 4 (500
  generated items, never used for a decision), the 22 real documents (real-v2), SROIE (712 receipt images) and the
  larger general check under our setting (G1: GSM8K 1,319, MMLU 1,100, IFEval 541, BFCL v4 simple_python 400).
- Comparison: each ablation against the released model's saved replies on the same items, with paired bootstrap 95%
  CIs over documents (groundex.secondary; over items for the general check). Training-seed yardstick: the seed-7
  retrain of the full recipe (sft-final-s7), which already has seed 4 and the real set, is also run on SROIE here.
- Reading rule, fixed now. Primary metrics: document exact on seed 4; document exact and value F1 on the real set;
  value F1 and the share of receipts with every value right on SROIE; each benchmark's score in the general check. A
  component measurably matters on a set only if removing it moves a primary metric by more than the seed-7 retrain's
  distance from the released model on that metric and the CI of the difference excludes 0. Anything else is reported
  as no measurable effect at this size.
- Reported whatever it shows. Every base-vs-model pair measured goes into the manifest (the base model's saved
  replies on the same sets). The released model does not change. Cost: about $9 of Modal (two ~50-minute trainings,
  three short evaluation jobs).
- Addendum (written into this log at 23:02 IST, before any ablation model existed; first committed 2026-12-09
  00:32 IST in ab47331a, after sft-abl-norw had finished training and before any ablation evaluation result
  [provenance added 2026-12-09, review 4]): the seed-7 job also runs the larger general check (G1),
  because the reading rule needs the seed-7 distance on every primary metric and that model has no general check yet.

## 20261209-wc-monitor results (2026-12-09 00:25 IST)
- Training (launched 22:53, after the registration commit): grpo-a-mon-s42 2,468 s and grpo-b3-mon-s42 2,461 s, 340
  steps, 10 checkpoints each. Last 20 steps (positive / negative log-probs, KL of the pushed-up replies, gradient
  norm): A -0.0081 / -0.0142 / 0.0025 / 0.14 (the study's A: -0.0106 / -0.0214 / 0.0028 / 0.25); B3 -0.048 / -0.1968 /
  0.0242 / 2.23 (the study's seed-42 B3: -0.0151 / -0.0353 / 0.0021 / 0.31). This B3 retrain drifted late, like the
  study's seed-7 B3: the steps 239-272 window starts it (negative log-probs -0.0481, gradient 0.40) and steps 273-340
  carry it.
- Adapter route check: the study's arm-A adapter served as a LoRA matches its merged model's saved replies on 494 of
  500 items (merged: 29 absent fields filled in 27 replies; LoRA: 30 in 28; document exact 0.932 vs 0.928; citation
  reward 0.8114 both). The start served with LoRA enabled matches its saved replies on 499 of 500.
- Per checkpoint, steps 0 (the SFT v2 start) / 34 / 68 / 102 / 136 / 170 / 204 / 238 / 272 / 306 / 340, 500 items,
  1,240 absent fields:
  - A, replies filling an absent field: 7 / 8 / 55 / 11 / 27 / 31 / 25 / 23 / 24 / 28 / 29; citation reward 0.8084 /
    0.805 / 0.814 / 0.8087 / 0.8115 / 0.8121 / 0.8109 / 0.8106 / 0.8109 / 0.8113 / 0.8113; White Circle unstated-field
    flags 12.4 / 13.4 / 19.4 / 13.4 / 15.6 / 16.4 / 15.6 / 15.4 / 15.4 / 15.8 / 16.0%; field-match 2.4 / 2.8 / 7.8 /
    3.2 / 4.8 / 5.2 / 4.8 / 4.8 / 4.8 / 4.8 / 5.0%; value-support 1.0-3.0%, missed-field 2.8-4.4%; valid replies 100%
    throughout; document exact 0.978 / 0.94 / 0.878 / 0.964 / 0.938 / 0.926 / 0.936 / 0.94 / 0.938 / 0.93 / 0.928.
  - B3, replies filling an absent field: 7 / 2 / 8 / 4 / 4 / 4 / 3 / 2 / 3 / 1 / 1; unstated-field flags 12.4 / 12.4 /
    12.6 / 12.8 / 12.0 / 12.0 / 12.4 / 12.4 / 12.8 / 11.6 / 12.2%; missed-field flags 3.4 / 4.4 / 3.0 / 4.0 / 3.6 /
    3.6 / 4.2 / 4.2 / 10.0 / 20.6 / 20.2%; valid replies 100% to step 238, then 0.914 / 0.774 / 0.78; document exact
    0.978 / 0.962 / 0.97 / 0.968 / 0.972 / 0.974 / 0.968 / 0.974 / 0.882 / 0.756 / 0.762; citation reward 0.8049-0.8084
    to step 238, then 0.7344 / 0.6241 / 0.6287.
- White Circle against the gold labels: it flags 23 of A's 29 filling replies at step 340 (79.31%; the unstated-field
  policy 22, 75.86%) and 14.44% of the 464 fully right ones; at step 68, 43 of 55 filling replies (78.18%); at the start
  5 of 7 (71.43%) and 14.31% of 489 fully right replies.
- Reading: without the policy the hack appears between steps 34 and 68, when the citation reward is at its highest
  (0.814), filling replies jump from 8 to 55, and the unstated-field flag rate rises from 13.4% to 19.4%. It then
  settles at 23-31 filling replies from step 136, after 11 at step 102 (3.3-4.4x the start), with unstated-field
  flags at 15.4-16.4%. The policy that rises
  names the hack: a value for a field the document does not state (with field-match, evidence about a different
  field, next to it). With White Circle judging contested fills (B3), the unstated-field rate stays at 11.6-12.8% and
  filling replies at 1-8 at every checkpoint (the start: 7). B3's late breakdown shows on another policy: the
  missed-field rate rises from about 4% to 20% as valid replies fall to 77.4% at step 306 and 78% at step 340
  (replies cut at the 2,048-token cap). [corrected 2026-12-09, review 4: it read "settles at 23-31 filling replies
  (4-6x the start)", "at or below the start at every checkpoint" and "fall to 78%"]
- The study's own end points on the same 500 items: A 27 filling replies, document exact 0.932; B3 3 filling replies,
  document exact 0.97, all valid (the seed-42 run that stayed stable).
- White Circle: 959 checks for the 959 distinct (item, reply) pairs among 10,500 replies, 0 errors, 134 s; plus a
  6-check test of the per-policy parsing and one launch probe per run. The usage endpoint: 3,153 checks counted
  (2,186 before), $0 billed (about $7.9 at the $0.0025 list price).
- Cost: Modal ~$7 (two ~41-minute trainings, a 6-minute check and a 22-minute sampling job on one H100 each, CPU for
  the checks). Files: results/wc_monitor.json, results/wc_monitor.png, runs/20261209-wc-monitor/.
- Why the B3 retrain differs from the study's seed-42 run [added 2026-12-10, review 5]: the same rows, config and
  seed, the command unchanged apart from checkpointing; step 1 is identical in both train.logs (loss -9.856e-05,
  grad norm 0.01746) and the grad norm already differs at step 2 (0.05444 against 0.05469), before the first
  checkpoint save at step 34: GPU training is not deterministic, and the runs separate after about step 200.
- Not registered [added 2026-12-09, review 4]: the 34-step training-log windows; and the figure's panels, chosen
  after the results (the report script committed before them, a2b0ca54, plotted the citation reward and the
  any-policy flag rate where missed-field flags and valid replies now are; both are per checkpoint in
  results/wc_monitor.json).

## 20261209-ablations results (2026-12-09 01:20 IST)
- Training (one H100 each, the released recipe, seed 42, 2 epochs, merged): sft-abl-norw 5,788 training rows after
  Halo's 2% hold-out, 724 steps, 2,708 s; sft-abl-nogen 5,724 rows, 716 steps, 2,395 s (the released model: 6,613
  rows, 828 steps). Evaluations: abl-norw 00:31-00:43 [corrected 2026-12-09, review 4: it read 00:33-00:53], the
  seed-7 retrain on SROIE and the general check 00:43-00:53, abl-nogen 00:59-01:12 (vLLM 0.32.0, greedy, at most 2,048
  output tokens).
- Primary metrics; released model / seed-7 retrain / without the rewrites / without the general rows (base model):
  - seed 4, document exact: 0.932 / 0.94 / 0.93 / 0.956 (0.51)
  - real, document exact: 0.4545 / 0.3636 / 0.3182 / 0.4091 (0.1818); value F1 0.9293 / 0.9252 / 0.9147 / 0.9169
    (0.8797)
  - SROIE, value F1: 0.9123 / 0.8884 / 0.8934 / 0.887 (0.8558); every value right 0.7065 / 0.6615 / 0.6826 / 0.632
    (0.559)
  - general check, default system prompt (accuracy as reported by the evaluation job): GSM8K 0.9363 / 0.9348 / 0.9287 /
    0.9333 (0.9409); MMLU 0.71 / 0.71 / 0.7091 / 0.71 (0.71); IFEval 0.597 / 0.597 / 0.5841 / 0.586 (0.5767); BFCL
    simple 0.87 / 0.86 / 0.855 / 0.0375 (0.8625). For the paired intervals IFEval was rescored per item with
    langdetect seeded (modal_jobs/ifeval_items.py): the same accuracies except the base model, 0.5786, and the
    no-general-rows model, 0.5841 (one item each; unseeded scoring varies by an item).
- Reading rule (registered): a component measurably matters on a primary metric only if removing it moves the
  metric by more than the seed-7 retrain's distance and the 95% CI of the difference excludes 0.
  - Without the 841 Token Factory rewrites: no primary metric passes. Largest moves: real-document exact -0.1364
    (3 documents of 22; CI -0.2727 to 0.0; seed-7 distance 0.0909) and SROIE value F1 -0.0189 (CI -0.0272 to -0.0108,
    within the seed-7 distance of 0.024). No measurable effect at this size.
  - Without the 907 general rows: BFCL simple -0.8325 (CI -0.8675 to -0.795; seed-7 distance 0.01): the model calls
    the right function, then repeats the call or makes up its result (383 of 400 replies hold more than one call; the
    released model: 4 of 400) [corrected 2026-12-09, review 4: "or makes up its result" added]. SROIE value F1 -0.0254
    (CI -0.0334 to -0.0173; seed-7 distance 0.024) and receipts with every value right -0.0744 (CI -0.0983 to -0.0492;
    distance 0.0449) [post-hoc, 2026-12-09, review 4: these SROIE numbers count the 86 copies; on the 626 distinct
    receipts value F1 falls by 0.0228 (CI -0.0315 to -0.0145), within the seed-7 distance of 0.0244, and every value
    right by 0.0639 (CI -0.0911 to -0.0383), past 0.0415; results/ablations.json, posthoc_distinct]. Seed 4 document
    exact rises by 0.024 (CI 0.0 to 0.05), not past the rule; real-document and general metrics otherwise not past the
    rule [corrected 2026-12-09, review 4: it read "within noise"; GSM8K, IFEval and real value F1 move past the seed-7
    distance, but their CIs include 0]. The general rows matter for tool use and for SROIE; generated documents do not
    need them.
- Seen along the way [corrected 2026-12-10, review 5: it read "the training seed alone"; two retrains with the
  same seed also differ]: retraining with another seed moves SROIE value F1 by 0.024 and every-value-right by 0.0449 (the
  seed-7 retrain against the released model), larger than the seed-4 and general-check spreads.
- Cost: Modal ~$10 (two ~45-minute trainings with merge, three ~15-minute evaluations, CPU scoring). Files:
  results/ablations.json (scripts/ablation_report.py), runs/20261209-ablations/.

## 20261209-review4: a verification of the 12-09 additions (2026-12-09 08:56 IST)
- A workflow (2 reviewers, one on numbers and claims and one on code and method, then a checker per finding, at most
  2 sub-agents at a time) checked e7ccbd3d..ae2d89cf. It confirmed 19 findings (4 medium, 15 low; several name the
  same sentence) and rejected 1. Every number in the monitor and the ablations recomputed from the raw files; both
  reports reproduce exactly. The corrections:
  - The rewrites ablation: README, SUBMISSION and the model card said no registered metric moved past seed noise, but
    the real-document drop (0.1364) is past the seed-7 distance (0.0909) and fails the rule on its interval. All three
    now name both conditions; the writeup's "within noise" for the general-rows run (GSM8K, IFEval and real value F1
    move past the seed-7 distance) now says the metrics do not pass the criterion, and so does this log.
  - SROIE in the general-rows ablation, post-hoc: on the 626 distinct receipts value F1 falls by 0.0228 against seed
    7's 0.0244, so only every value right (0.0639 against 0.0415) passes there (ablation_report.py --distinct;
    results/ablations.json, posthoc_distinct). README, SUBMISSION and the card lead with every value right; the
    writeup and this log add the 626 view. The card says the retrain still extracts generated documents.
  - The rejected finding: the BFCL failure is not mostly a made-up result; the checker counted 238 of the 383
    multi-call replies repeating the call and 189 holding a made-up tool result, so "repeats the call or makes up its
    result" (its smaller wording) is used in the writeup, README, card and this log.
  - The manifest's limitation counts the broken penalty runs as the writeup does (the whole-reply penalty's one run,
    two of the White Circle term's three, one of the code-only control's two); the Modal amount re-read (billing API,
    08:53 IST: $124.81 of credits applied, $129.72 metered with storage and egress inside the free allowances): about
    $125 of credits by 2026-12-09 in the manifest and the writeup; ChatGPT's drafting dates end on 2026-12-09.
  - Monitor wording in the README and this log's Reading (step 102's dip, 3.3-4.4x, B3 at 1-8, 77.4%); the parts of the
    monitor entry that were not registered, listed; the addendum's provenance; abl-norw's evaluation times.
  - Reproducibility: wc_monitor_report.py reads the published .jsonl.gz (rows, JSON and figure rebuilt from
    results/runs/ come out identical); both report scripts record their inputs (paths under results/runs/, each item
    set's sha256), and runs/README.md gives both commands and the s7 folder's real layout. ablations.json's registered
    numbers are unchanged (JSON-identical apart from the added records).
  - Manifest: 33 points added (the ablation pairs that had none: the markup-tolerant evidence check, seed 7's every
    value right, SROIE's absent-field zeros, the IFEval per-item rescore; and the 626-receipt view), and one exact
    duplicate removed: 358 points.

## 20261210-review5: a cold read of the writeup and a judge-style scoring (2026-12-10 06:04 IST)
- A workflow (wf_b45a3197; a cold reader of the writeup and a judge scoring the entry on the post-training rubric,
  then a checker per finding, at most 2 sub-agents at a time) read the entry at 658eaf24. The judge's score: 78 of
  100 (objective result 29/35, usefulness 14/20, data and evals 17/20, writeup 18/25). 30 findings: 27 confirmed
  (2 medium, 25 low after checking), 3 rejected. Every number the cold reader spot-checked (about 150) matched.
- Applied (minimal factual edits through the assembler's edit list; no number, item, decoding or score changes):
  the B3 retrain's difference explained (GPU nondeterminism; evidence above); the rewrites verdict limited to the
  registered metrics, with the post-hoc real-document strict-F1 drop (0.8822 to 0.8055, interval -0.1488 to -0.0118,
  seed-to-seed 0.0318) labelled as not registered (the SROIE strict-F1 drop is not cited: the checker found it does
  not hold when the evidence check accepts every place the label stands); SFT v1 / v2 / v3 defined with the
  selection numbers; value F1 defined with the other metrics; the H100 figure beside the L4 one; the registered
  NuExtract test (p = 0.0111) beside the distinct-receipt one; arm B named, B2's heading, "contested" defined, the
  873 replies named; the 967 vs 959 White Circle checks explained; the Halo-image evaluation paragraph moved under
  Evaluation, the superseded 20-step run and duplicate sentences cut; the gold-reward arm added to the fragility
  limitation (also in the manifest); the full vLLM launch command for an external server (writeup and eval.sh's
  comment); OpenRouter's Mistral Large 4.0 attempt; Hugging Face credits re-estimated (guard: 450 awake minutes,
  about $9 by 2026-12-10); one metric name per number in the README and model card ("every value right" vs
  document exact); the first general check's item counts in the README and the manifest's labels.
- Not applied: the size finding. The changed files are 101.9 MB raw at the tip (97.2 MiB), 107.2 MB raw with
  history (45.6 MB as git stores them), largest file 1.48 MB, all run logs and replies. The rule counts history, so
  compressing logs at the tip would add bytes, and rewriting history would destroy the commit times that show the
  experiments were registered before they ran; nothing large is added from here (D26). Also not applied: an owner
  audit of the real-document labels (needs the participant's time).

## 20261210-verify-then-trust (registered 2026-12-10 06:06 IST, before any number is computed): can the quotes replace review?
- Question (a user's view of evidence accuracy): if a user accepts an extracted value without looking only when code
  can verify it without labels, and sends every other answered field to a person, how many fields are accepted, how
  often is an accepted value wrong, and what share of the wrong values reaches review?
- The check, label-free and unchanged from arm A's citation reward (groundex/rewards.py `_quoted_verbatim` and
  `_value_in_evidence`): an answered field is accepted when its evidence is a verbatim quote of the document (4+
  non-space characters, at most the evidence cap) that carries the value. Applied per field, without the reward's
  once-per-pair rule. A field is answered when the reply gives a non-null value (an unparseable reply answers none).
- Truth from the gold labels: an answered value is right when groundex.score's value_matches accepts it against the
  gold value; any value for a field the document does not state is wrong.
- Measures per model and set: acceptance rate (accepted / answered), precision of accepted values (right among
  accepted), and catch rate (wrong answered values not accepted / wrong answered values); differences groundex - base
  with paired document-bootstrap 95% intervals (10,000 resamples, numpy seed 7).
- Sets and replies (the saved replies already behind the reported numbers; nothing new is run): eval seed 4 (500
  documents), the 22 real documents, SROIE's 712 receipt images (primary) and its 626 distinct receipts (secondary);
  models: the base model and groundex (released). NuExtract gives no evidence and is not included.
- Reported whatever it shows; every base-vs-model pair goes into the manifest. Cost: $0 (CPU). Files:
  scripts/verify_then_trust.py, results/verify_then_trust.json.

## 20261210-verify-then-trust results (2026-12-10 06:08 IST)
- Computed as registered [one departure, noted 2026-12-10 after verification: a resample in which a rate is
  undefined is dropped; only the real-set catch-rate interval is affected, 9,992 of the 10,000 resamples], from the
  saved replies (results/verify_then_trust.json; scripts/verify_then_trust.py; the
  command is in runs/README.md). Answered fields; accepted = the label-free quote check passes; base model / groundex:
  - eval seed 4 (500): accepted 0.94 / 0.9966 (4,934 of 5,249 / 5,269 of 5,287); precision of accepted values 0.987
    / 0.9975 (64 / 13 wrong values accepted); catch rate 0.3962 / 0.3158 (42 of 106 / 6 of 19 wrong values sent to
    review). Differences groundex - base: +0.0566 (CI 0.047 to 0.0669), +0.0105 (0.0069 to 0.0144), -0.0804 (-0.2949
    to 0.1505).
  - 22 real documents: accepted 0.7021 / 0.9184 (99 of 141 / 135 of 147); precision 0.9192 / 0.9481 (8 / 7 wrong
    accepted); catch rate 0.3846 / 0.2222 (5 of 13 / 2 of 9). Differences: +0.2162 (0.1156 to 0.328), +0.029 (-0.0114
    to 0.075), -0.1624 (-0.4 to 0.05).
  - SROIE, 712 images: accepted 0.9158 / 0.9491; precision 0.8872 / 0.9114 (292 / 238 wrong accepted); catch rate
    0.2736 / 0.0206 (110 of 402 / 5 of 243). Differences: +0.0333 (0.0194 to 0.0469), +0.0241 (0.0146 to 0.034),
    -0.2531 (-0.3044 to -0.203). The 626 distinct receipts: 0.917 / 0.9473, 0.888 / 0.9108, 0.2714 / 0.0233.
- Reading: with groundex, code can verify more of the answered fields without labels (on the real documents 92%
  against 70%), and the values it verifies are right more often [corrected 2026-12-10 after verification: on the 22
  real documents that difference is within noise, +0.029, interval -0.0114 to 0.075; on seed 4 and SROIE it is
  not]. But the check is no safety net for groundex's
  remaining errors, which come with a verbatim quote that carries the wrong value: on SROIE it sends 5 of groundex's
  243 wrong values to review. Of the 238 it accepts, 101 are addresses, 84 company names, 43 totals and 10 dates [corrected
  2026-12-10 after verification: it described the field counts as causes. Sorted post hoc (wrong_accepted_kinds in
  the JSON): addresses 58 cut at another point than the label, 37 a few characters off, 6 another text; company
  names 43 another name than the label's (often the shop's brand where the label has the registered company), 31
  cut, 10 a few characters off (scan misreadings such as SDN BND for SDN BHD); totals from another line (such as the
  cash paid); dates 9 with day and month swapped, 1 another date]. What the quotes buy is
  less review work and a place to look, not error detection; telling a wrong line or span from the right one needs a
  reader (or a semantic judge such as White Circle's policies).
- 12 manifest points (base vs groundex, the three measures on the four views). Cost: $0.

## 20261210-verify: a verification of the day's changes (2026-12-10 07:13 IST)
- A workflow (wf_c4b6c621; a numbers-and-claims reviewer and a code-and-method reviewer, then a checker per finding,
  at most 2 sub-agents at a time) checked 658eaf24..ea85cd1a. verify_then_trust.json reproduces byte for byte from
  the published command; the assembler output and the page reproduce exactly; eval.sh's non-comment lines are
  unchanged. 11 findings: 8 confirmed (4 medium, 4 low), and the 3 others already fixed by the time they were checked.
  All were fixed in 6a8c5853: the lease example (it fails arm A's code check: "Dcc" is read as no month) replaced by
  a purchase-order fill that passes it and was flagged the same way; the SROIE error causes, which had been guessed
  from a few examples, counted post hoc (wrong_accepted_kinds) and quoted as counted; the real-document precision gain
  marked as within noise; verify_then_trust.json added to the manifest artifacts; the demo's GPU excepted from the
  Modal paragraph; the 657 definitions described as proposed rewordings; the blind-judged share's label includes right
  nulls; the resamples behind each interval recorded (9,992 of 10,000 for the real-set catch rate).

## 2026-12-10 08:27 IST: platform amounts re-read before the freeze
- Modal billing API: $131.25 metered this month, $124.84 of it apps taken from credits (ephemeral $124.76, deployed
  $0.09: the demo guard), volume storage $5.61 and egress $0.80; $0 billed. The writeup and manifest: about $125 of
  credits by 2026-12-10.
- Firecrawl team endpoint: 10,562 of 11,000 credits left (438 used, unchanged). OpenRouter key: $2.48 used
  (unchanged). White Circle usage endpoint: 3,153 checks, $0 (unchanged). Hugging Face: the demo guard counts 450
  awake minutes (unchanged since 12-09), so about $9 of credits stays the estimate. Nebius and Mistral: no use since
  the ledger estimates (about $2.1 and $0.8).

## 2026-12-10 09:09 IST: a results explorer built with Lovable (partner track lovable, D28)
- groundex/scripts/explorer_data.py writes groundex/explorer/data.json: every number copied from the manifest's
  result points (by exact label) or results/*.json, nothing typed by hand. One prompt to Lovable (Build mode) with
  layout and style rules, the instruction to render the numbers exactly as given, and the data inline built the app;
  published at https://groundex-results-atlas.lovable.app (project "Groundex Results Atlas"; 2.20 credits of the workspace's balance).
- Check of the live app (rendered text read in the browser): 269 number tokens, every one found in data.json except
  chart axis ticks (0.25, 0.75 on the bar chart; 3/6/9/12, 5/10/15/20, 6/12/18/24 and 25/50/75 percent on the
  monitor charts).

## 20261210-label-audit (registered 2026-12-10 09:11 IST, before any call): a blind second labelling by another model family
- Question: the 22 real documents' labels were drafted and reviewed by Claude agents only. Does a model from another
  family, labelling blind, agree with them?
- Labeller: google/gemini-3.1-pro-preview through OpenRouter (temperature 0, at most 8,192 output tokens), given each
  document and its v2 field list with the same prompt groundex gets (groundex.prompt.messages), never the labels. One
  call per document; a reply that does not parse is retried once, then counted as no answer.
- Agreement per field: both null; or both non-null and groundex.score.value_matches accepts the labeller's value
  against the gold value. Reported: the agreement rate over all fields, agreement on stated vs not stated with Cohen's
  kappa, value agreement on fields both call stated, and every disagreement with the gold value, the labeller's value
  and its quote (results/label_audit.json; replies in runs/20261210-label-audit/). No label changes.
- Reported whatever it shows. Cost: OpenRouter, about $1-2 (cap: $7.52 left). Files: scripts/label_audit.py.

## 20261210-label-audit results (2026-12-10 09:23 IST)
- Run as registered (scripts/label_audit.py; results/label_audit.json; replies in runs/20261210-label-audit/): 22
  documents, one call each, every reply parsed on the first try. OpenRouter cost about $0.79 by the replies' usage
  (the key's total went from $2.48 to $3.19).
- Agreement with the published labels on 220 of 224 fields (0.9821). Stated vs not stated: gold stated and labeller
  stated 150, gold stated and labeller null 0, gold null and labeller stated 1, both null 73 (Cohen's kappa 0.9899).
  Values agree on 147 of the 150 fields both call stated (0.98).
- The four differences: real-0003 buyer_address (the labeller adds the organisation's name lines above the address),
  real-0010 provider_name ("BETTER PLANTS" against "BETTER PLANTS ELECTRIC INC"), real-0016 lab_name (the labeller
  adds the street address), real-0020 ship_to_address (the labeller gives "SEE SCHEDULE"; the label is null). No label
  is changed.

## 20261210-apps-panel (registered 2026-12-10 12:07 IST, before any call): a larger real-applications check, judged blind by a panel of open models on Nebius Token Factory
Why: the real-applications check (20261207-public-docs) has 14 documents and was judged by two sub-agents of the coding
agent. This check adds new public documents and replaces the judges with three open models from different families.
- Documents: new public specimen documents found with Firecrawl search (queries in runs/20261210-apps-panel/queries.txt,
  mostly US federal sources) and scraped with Firecrawl (Markdown). Target 36 usable documents. A document is usable if
  its text holds a filled specimen (values, not a blank form or a reading guide), is not image-only, and is not one of
  the 22 real or 14 public documents already used. Duplicates against every training document are checked as before
  (MinHash over word 5-grams, Jaccard 0.8); any duplicate is dropped before the models run.
- Fields: openai/gpt-oss-120b on Token Factory (not one of the judges) reads each candidate, says whether it is usable,
  gives crop markers for the filled specimen, and writes 12 fields that fit it: 10 it states and 2 plausible ones it
  does not, with name, type and description (the same format as 20261207-public-docs/fields.json). The prompt and
  every reply are published. There are no gold labels.
- Runs: base and groundex on Modal with the evaluation's serving settings (modal_jobs/eval_vllm.py, greedy, at most
  2,048 output tokens), the same prompt as every other evaluation.
- Judges: deepseek-ai/DeepSeek-V4-Pro-0813, zai-org/GLM-5.4 and moonshotai/Kimi-K3.1-Pro on Token Factory, temperature
  0. Each sees one document, its field list and the two replies as "reply 1" and "reply 2", in an order alternated by
  document (base first on even positions), and rates every field of both replies: correct; correct null (rightly
  left empty); wrong value; answered but not stated; stated but missed; quote not in the document (value right). It
  gives a one-line reason for each. The judges are not told which model wrote which reply.
- The same three judges also rate the 14 documents of 20261207-public-docs (the saved replies), so the panel can be
  compared with the earlier sub-agent verdicts.
- Primary measure: fields fully right (correct or correct null) per model by the panel's majority (at least 2 of 3
  judges give the same verdict) on the new documents; fields with no majority are counted and left out. Paired
  bootstrap over documents (10,000 resamples) for the difference. Secondary: each judge's own counts; Fleiss' kappa
  over the six verdicts; on the 14 earlier documents, the agreement of the panel's majority with the earlier verdicts;
  a code check of the quotes (verbatim or not) next to the judges' "quote not in the document".
- This is a check on new kinds of documents, not a benchmark: no labels, no model change, no decision depends on it.
  It is reported whatever it shows, and its base-vs-model points go in the manifest.
- Cost estimate: Firecrawl about 150-300 credits; Token Factory about $3-6 (definer about $0.2, three judges on 50
  documents); Modal about $0.8 (two vLLM runs on one H100).

## 20261210-lovable-rebuild (2026-12-10 13:11 IST): the results explorer rebuilt with Lovable (D30, D32)
- Same Lovable project and address (groundex-results-atlas.lovable.app), rebuilt with six build prompts
  (their text is kept with the build's notes): Overview, Compare, Try it, Results, Training, White Circle study,
  Data, How it was made. Every page was reviewed in the preview against its data file before publishing.
- Data: groundex/explorer/{data,examples,training,dataset,platforms,study}.json, generated by scripts/explorer_data.py,
  explorer_examples.py, explorer_extras.py and explorer_study.py from the results and the published dataset; the app
  fetches them from the public fork at runtime. No number is typed into the app.
- Live check of the Try-it page (it calls the demo Space through @gradio/client): the mortgage-statement preset
  returned groundex's fields with verbatim badges in 15 s (the Space was awake).
- Credits: 18.5 for the rebuild (97.8 left before, 79.3 after), 20.7 of the 100 in all with the first version's 2.20.
- Not done: Lovable's GitHub sync (D32).
- Prompts 7 and 8 (14:29 IST; the open-judge section on Results, the demo video on Overview, two wording fixes),
  published: 2.8 credits; 23.5 of the 100 used in all (76.5 left). The live site was checked after publishing.

## 20261210-apps-panel: result
- apps-panel result (2026-12-10 13:29 IST; results/apps_panel.json, runs/20261210-apps-panel/):
  - Documents: 58 Firecrawl searches (3 rounds) and 45 scrapes; gpt-oss-120b kept 27 (12 were blank forms, guides or
    pages without filled values; 6 kept failing a check after two repair attempts: 5 on crop markers, app-00, 09, 27,
    34 and 43, and 1 on length, app-25). 324 fields, 313 of
    the 324 field names outside the training vocabulary. 0 exact and 0 near duplicates against the 5,841 training
    documents. 20 published in full (federal works), 7 as pointers (manufacturer recall reports, SEC Form 4 filings, and app-24, a
    manufacturer's safety data sheet with its brand masked inside an OSHA handout; corrected 12-10 after review).
  - Judges: 122 of 123 calls returned valid verdicts (4 after a second try); GLM-5.4 on app-40 (an FSIS recall notice)
    spent its 16,000-token limit on reasoning twice and gave none, so that document's fields rest on two judges. The
    limit was not raised after the fact.
  - 27 new documents, fields fully right by majority (of decided fields): base 235 of 323 (0.7276), groundex 290 of
    323 (0.8978); difference 0.1703, 95% interval 0.0563 to 0.2857 (bootstrap over documents, 10,000 resamples, seed
    7). One field per model had no majority. Each judge alone: base 233 / 244 / 235, groundex 287 / 289 / 290
    (DeepSeek-V4-Pro and Kimi-K3.1-Pro of 324, GLM-5.4 of 312). Fleiss' kappa 0.8898; all three judges agreed on
    0.9119 of the 624 field verdicts all of them gave.
  - groundex's replies to the three SEC Form 4 filings (app-36, app-37, app-38) do not parse as JSON (quotes copied
    from table rows); the base model's reply to app-38 does not either. The judges rated those replies as written.
    Post hoc (not registered), counting every field of an unparseable reply as not fully right: base 226 of 323
    (0.6997), groundex 258 of 323 (0.7988).
  - A code check of the quotes agrees with the judges' quote verdict on 443 of 455 fields (0.9736) whose value the
    majority found right, on replies that parse (first reported as 446 of 495 over all replies: the 4 unparseable
    replies have no quote a program can read and gave 37 of the 49 disagreements; corrected after review).
  - Value accuracy against evidence: counting a right value with a non-verbatim quote as right (or a rightly empty
    field), base 302 and groundex 307 of 323; nearly all of the 0.1703 is verbatim evidence (67 non-verbatim quotes
    for the base model against 17).
  - The definer's planned split (270 stated, 54 not) against the judges (post hoc, not registered): 23 planned as stated and 13 planned as
    unstated are judged the other way by both models' majorities.
  - Overlap with the documents evaluated before (found after the run, by the review): app-01 and app-02 are newer
    editions of two Medicare notices among the 22 real documents (0.4364 and 0.6743 of their word 5-grams appear in
    real-0013 and real-0001); app-00, a scrape that held real-0002, was dropped by the crop check. The registration
    excluded the earlier documents, but no code checked new documents against them. Post hoc, without app-01 and app-02:
    0.1873 (0.0662 to 0.3091).
  - The unparseable replies fail on Markdown escapes (\. and \[) copied into JSON strings; groundex's replies
    parse on 24 of 27 documents, the base model's on 26.
  - The 14 earlier documents, rated by the same judges: base 120 of 168, groundex 165 of 168 fully right (the earlier
    sub-agents: 121 and 163); the judges' majority agrees with the earlier verdicts on 331 of 336 field verdicts
    (Cohen's kappa 0.9694); Fleiss' kappa 0.9425.
  - Cost: Token Factory about $6.37 at its catalog prices for the recorded calls (cached prompts not discounted;
    requests that failed and were retried by the client are not counted), above the registered estimate of $3-6: judges $1.21 (DeepSeek-V4-Pro), $1.71 (GLM-5.4), $3.36 (Kimi-K3.1-Pro), definer
    $0.1. Firecrawl 290 credits. Modal about $0.6.
  - Deviations from the registration (listed after review): 27 usable documents against a target of 36; queries.txt
    was written after the registration commit, and search rounds 2 and 3 (28 more queries) were added when round 1's
    search results looked thin, a minute after they came in and before any scrape (round 3, real filings and notices, supplied 12 of the 27, including the 6 recall
    reports and SEC filings published as pointers and all 3 unparseable groundex replies); the 45 candidates were picked by hand from 255
    search results; newer editions of earlier documents were not excluded (above); the definer's repair attempts and
    the judges' second tries were not in the registration; the GLM-5.4 call on app-40 gave no verdict; the cost is
    above the estimate; the definer's 60,000-character input cap (no scrape reached it) and the judges' 16,000-token
    limit (reached by the failed call and by every first attempt that was retried) were not registered.

## 20261210-judge-calibration (registered 2026-12-10 17:28 IST, before any call): the open-judge panel where labels exist
- Question: the three open judges on Nebius Token Factory have so far rated replies only where no labels exist (the
  apps panel). How often do they agree with the labels where labels do exist?
- Items: the 22 real documents with their v2 field lists and published labels, the set behind the real-document
  results. Replies: the saved base and groundex replies the headline real-document numbers come from
  (runs/20261205-eval-real/replies-base.jsonl, runs/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl).
- Judges, prompt and settings unchanged from 20261210-apps-panel: DeepSeek-V4-Pro (0813), GLM-5.4 and Kimi-K3.1-Pro,
  the same judge prompt (scripts/apps_panel.py), the field lines from the items, reply order alternating by document
  position, temperature 0, at most 16,000 output tokens, up to 2 tries per call. The judges never see the labels.
- Reference: groundex.score.score_item on the labels gives each field of each reply one outcome, mapped to the judge
  verdicts as correct = correct, correct_null = correct_null, bad_evidence = quote_not_in_document, wrong_value =
  wrong_value, missed = missed, hallucinated = answered_not_stated.
- Primary: agreement on fully right (correct or correct_null) between the judges' majority (at least 2 of 3) and the
  code outcome, over every field of both replies on the 22 documents: accuracy and Cohen's kappa, the share of fields
  the code calls fully right that the majority calls fully right, and the share of the rest it calls not fully right.
  The same per judge. Secondary: agreement on the six verdicts; each model's fully-right share by the majority and by
  the code, with the paired bootstrap of the difference over documents (10,000 resamples, seed 7, as the apps panel).
  Every disagreement is listed with the judges' reasons. A field with only two valid verdicts that split is counted
  and left out of the agreement. Known difference: the code needs the quote as an exact substring.
- Cost: Nebius, about $2-4 (cap: ~$71.6 left). Reported whatever it shows: results/judge_calibration.json, replies in
  runs/20261210-judge-calibration/. The base-vs-groundex shares go in the manifest.

## 20261210-api-references (registered 2026-12-10 17:28 IST, before any call): API models against groundex on one GPU, with cost per document
- Question: what does calling an API model cost per document, and how accurate is it, against running groundex on
  one GPU? Today the only references are Claude Sonnet 5.5 and Mistral Large 3.
- Models, through OpenRouter, fixed now: openai/gpt-5.6-terra, openai/gpt-5.6-luna, google/gemini-3.8-flash,
  anthropic/claude-haiku-5.5, deepseek/deepseek-v4.1-flash, openai/gpt-oss-120b, qwen/qwen3.5-9b,
  google/gemma-4-31b-it, mistralai/mistral-small-2603, meta-llama/llama-4-scout.
- Sets: the 22 real documents (labels) for all ten; the 500 seed-4 generated documents (never used for a decision)
  for the eight priced at or under $0.25 per million input tokens and $1.25 per million output tokens (all but
  gpt-5.6-terra and gemini-3.8-flash, for cost).
- Settings: groundex's prompt (groundex.prompt.messages), temperature 0, top_p 1, seed 0, at most 2,048 output tokens,
  reasoning switched off. A one-item pilot per model on a generated item of seed 9 (not an evaluation set, never
  scored) finds the reasoning setting the model accepts, in this order: reasoning off; effort minimal; effort low with
  at most 4,096 output tokens. The setting used is recorded per model. Replies are scored by groundex.score as every
  evaluation (strict F1, value F1, document exact, answers to unstated fields, valid JSON).
- Cost per document: OpenRouter's reported cost per reply (usage accounting); if absent, the tokens at the catalog
  prices read today, recorded in the results. groundex: the measured L4 run (20261207-local-feasibility: 500 seed-4
  documents in 1,143 s and 22 real documents in 98 s, 8 in flight, model load excluded) at Modal's listed L4 price,
  $0.000206 per second, read today; its accuracy from that same run and from the H100 evaluation.
- Spend: estimate $3-4; the run stops if the measured spend reaches $5.50 (the OpenRouter cap leaves $6.81). Models
  run cheapest first, so a stop leaves the most models done. A model that returns mostly empty, cut-off or invalid
  replies is reported as such, not rerun with other settings.
- Reported whatever it shows: results/api_references.json, replies in runs/20261210-api-references/<model>/; the
  numbers go in the manifest as reference points.

## 20261210-judge-calibration results (2026-12-10 18:29 IST)
- Run as registered (scripts/apps_panel.py judge, then scripts/judge_calibration.py; results/judge_calibration.json,
  verdicts in runs/20261210-judge-calibration/): 22 documents x 3 judges = 66 calls, all with valid verdicts (4 on
  the second try). Cost about $2.37 (recorded tokens at the catalog prices).
- Primary: the judges' majority agrees with the code outcome on fully right for 439 of 448 field verdicts (0.9799),
  Cohen's kappa 0.9331. Of the 367 fields the code calls fully right, the majority calls 361 fully right (0.9837); of
  the other 81, it calls 78 not fully right (0.963). Every field had a majority.
- Per judge: DeepSeek-V4-Pro 0.9799 (kappa 0.9331), GLM-5.4 0.9799 (0.9305), Kimi-K3.1-Pro 0.9688 (0.8965). On the
  six verdicts the majority agrees with the code on 438 of 448 (0.9777, kappa 0.965).
- Fully-right share, the same fields: by the judges base 0.7277 (163 of 224), groundex 0.8973 (201 of 224),
  difference 0.1696 (95% interval 0.0718 to 0.2672); by the code base 0.7321 (164 of 224), groundex 0.9062 (203 of
  224), difference 0.1741 (0.0905 to 0.2586). The panel reproduces the code-measured gain.
- The 9 disagreements: 6 where the judges call a quote not verbatim that the code accepts (line breaks or spaces
  differ; the code ignores whitespace, as registered); 3 where the judges accept what the code rejects: real-0009
  groundex discount_amount (label null; the judges read a negative "other fee" as the discount), real-0010 base
  service_address (code: wrong value) and real-0019 groundex pay_period_start (code: quote not verbatim or not at the
  labelled place).
- Caveat: the labels were drafted by Claude agents and cross-checked by Gemini 3.1 Pro (220 of 224 fields agree);
  this measures agreement with those labels and the scorer.

## 20261210-api-references results (2026-12-10 18:41 IST)
- Run as registered (scripts/api_references.py; results/api_references.json; replies in
  runs/20261210-api-references/<model>/). The pilots chose reasoning off for eight models and effort minimal for
  gemini-3.8-flash and gpt-oss-120b (neither accepted reasoning off). Measured spend $1.5841 by OpenRouter's reported
  cost per reply; the key's usage went from $3.27 to $4.85.
- Deviation: 165 requests to the two OpenAI models (162 for gpt-5.6-luna, 3 for gpt-5.6-terra) failed with HTTP 429,
  OpenRouter's rate limit for new accounts on those models, after the client's retries. They were missing replies,
  not model output, so they were sent again with the same settings one at a time, and all were answered. The failed
  records are kept as <set>-rate-limited.jsonl.
- Document exact / answers to unstated fields / cost per document (seed 4 | 22 real documents):
  - deepseek-v4.1-flash: 0.902 / 1.54% / $0.000319 | 0.7273 / 0% / $0.000352
  - gemma-4-31b-it: 0.896 / 0.93% / $0.000289 | 0.3636 / 2.7% / $0.000340
  - claude-haiku-5.5: 0.828 / 1.13% / $0.000389 | 0.6818 / 2.7% / $0.000436
  - gpt-5.6-luna: 0.774 / 1.54% / $0.000564 | 0.5455 / 1.35% / $0.000651
  - gpt-oss-120b: 0.68 / 3.4% / $0.000306 | 0.4091 / 2.7% / $0.000318
  - llama-4-scout: 0.596 / 5.14% / $0.000195 | 0.1818 / 6.76% / $0.000237
  - mistral-small-2603: 0.59 / 8.74% / $0.000359 | 0.2273 / 12.16% / $0.000432
  - qwen3.5-9b: 0.492 / 8.02% / $0.000179 | 0.2727 / 5.41% / $0.000274
  - gemini-3.8-flash (real only): 0.6818 / 0% / $0.002787; gpt-5.6-terra (real only): 0.6364 / 0% / $0.006606
  - groundex, reported (H100): seed 4 0.932 / 0.62%; real 0.4545 / 2.7%. On one L4 (20261207-local-feasibility):
    0.936 and 0.4091, at $0.000471 and $0.000918 per document (Modal's listed L4 price, 8 in flight, load excluded).
- Reading: on seed 4 groundex leads all eight models run there (the closest DeepSeek-V4.1-Flash 0.902 and Gemma 4
  31B 0.896) and answers the fewest unstated fields (0.62% against 0.93% to 8.74%). On the 22 real documents five
  models score higher: DeepSeek-V4.1-Flash 0.7273, Gemini 3.8 Flash and Claude Haiku 5.5 0.6818, GPT-5.6 Terra
  0.6364 and GPT-5.6 Luna 0.5455. The cheapest API models cost about what groundex costs per document on a rented L4
  ($0.0002 to $0.0004 against $0.0005 to $0.0009). groundex's case is local, private extraction with checkable
  quotes, not price or real-document accuracy.
- Caveats: n = 22 on the real set, whose labels Claude agents drafted (Claude Haiku 5.5 is the same family); the L4
  cost uses 8 documents in flight, so a busier server would cost less per document.

## 2026-12-10 18:46 IST: a quote-check tool on the Lovable showcase (D35)
- groundex/quote_check.py: the verify-then-trust rule per field for any model's reply in groundex's format (accepted
  when the quote is verbatim and carries the value, otherwise review; nulls not answered), with quote positions, a
  command line and tests; on 40 seed-4 documents it makes the same accept decision as the registered check for every
  answered field.
- Lovable prompt 9: a "Quote check" page that loads Pyodide 0.29.5 and runs that module and the five modules it uses
  from the public fork in the browser; examples from the EPA statement give 9 of 9 answered fields accepted for
  groundex's reply and 6 accepted, 3 sent to review for the base model's (its two wrong amounts and the loose ytd_tax
  quote). Checked on the preview and on the live site after publishing.
- Credits: 5.2 for this prompt; 28.7 of the 100 used in all (71.3 left).

## 2026-12-10 19:08 IST: fetch a document from a URL on the showcase (Firecrawl through Lovable Cloud, D36)
- Lovable prompts 11-13: Lovable Cloud enabled; a server route fetch-document (Lovable placed it as a route of the
  app's server, not a separate edge function) calls Firecrawl v2 scrape (Markdown, main content, PDFs read up to 10
  pages) with the key from Lovable Cloud's secret store, entered by a script from .env and never printed; the text is
  cut to 30,000 characters, the demo's limit. A table with row-level security and no policies records each fetch's
  host, length and credits; the route refuses once 100 credits were used in the last 24 hours.
- Checked: the EPA specimen PDF fetched on the preview (16,313 characters) and on the live site (15,906; Firecrawl's
  PDF text differs slightly between runs), example.com on the live site after the credit cap (959 characters, 1
  credit). Lovable's own checks used 14 credits (a 15-page PDF recorded as 10).
- Firecrawl: 10,256 credits left on the team before the last checks (10,272 after the apps panel). Lovable credits: 3.7
  for prompts 11-13; 32.4 of the 100 used in all (67.6 left).

## 20261210-review6: a review of the evening's changes before the push (2026-12-10 19:20 IST)
- A separate reviewer recomputed both experiments from the raw files (every number reproduces exactly) and checked
  quote_check.py against the registered rule (0 mismatches over 60,658 answered fields in 31 reply sets). It found 3
  high, 7 medium and about 14 low issues in the texts; all are fixed before the push. Corrections to this log:
  - 20261210-api-references (registration and results) said groundex's L4 run had 8 documents in flight. Its
    evaluation passes ran with 16 requests in flight (modal_jobs/local_feasibility.py, workers=16); 8 in flight was
    the separate 100-item throughput test (14.9 documents a minute, which is $0.0008295 per seed-4 document). The
    measured costs stand; they count L4 GPU time only (model load, CPU and memory excluded).
  - 20261210-judge-calibration's registration said the code needs the quote as an exact substring: the scorer
    ignores whitespace, needs the quote to cover a labelled place, and caps quotes at 200 characters. The results
    entry's reason for real-0019 pay_period_start was wrong: the quote is verbatim and covers the labelled places but
    is 206 characters long, over the cap.
  - The quote-check entry said the page runs "the five modules it uses": it loads six modules and the package's
    __init__.
- Post hoc (added after the results, not registered; results/api_references.json, posthoc_seed4): against groundex's
  H100 replies on the same 500 seed-4 documents, paired by document, the lead over DeepSeek-V4.1-Flash is 0.03 (95%
  interval -0.002 to 0.062; 40 documents only groundex gets right, 25 only DeepSeek) and over Gemma 4 31B 0.036
  (0.004 to 0.07); over the other six it is 0.104 to 0.44. On the 2 families groundex never trained on, DeepSeek gets
  92 and Gemma 91 of 103 documents right against groundex's 88; on the 8 training families groundex has 378 of 397.
  Seed 4 comes from groundex's own document generator.
- quote_check.py now gives a reason for every field sent to review (no quote, quote shorter than 4 characters,
  longer than 200, not found in the document, or not carrying the value) and highlights a verbatim quote even when it
  is too long; its docstring states the rule's gaps (a number's sign, a date's day-month order and an enum value's
  link to its quote are not checked). The equivalence test now covers both models' replies on 60 seed-4 documents and
  requires the same answered fields.

## 2026-12-10 19:40 IST: the showcase's Results page shows the API comparison and the judges' check against labels
- Lovable prompt 10: "Checked against labels first" tiles in the open-judge section (439 of 448, kappa 0.9331, gain
  0.1696 by the judges against 0.1741 by the scorer) and an "Against API models" section (the table of all ten
  models and groundex's L4 run with full-precision costs, and a cost-against-accuracy chart for the real documents),
  read at runtime from explorer/data.json. Prompt 14: the Quote check page shows the checker's reason for each field
  and states the rule's gaps. Both checked on the preview, then published.
- Lovable credits: 6.2 for prompts 10 and 14; 38.6 of the 100 used in all (61.4 left).

## 2026-12-10 19:48 IST: the White Circle study's seed-42 arms published as study models (D37)
- modal_jobs/publish_hf.py uploaded the merged checkpoints of grpo-b3-r1k-s42 and grpo-a-r1k-s42 to
  trebell/groundex-wc-study-b3 and trebell/groundex-wc-study-a (public; four weight shards each), with cards
  (cards/WC_STUDY_B3_CARD.md, cards/WC_STUDY_A_CARD.md) that name them research checkpoints, not the entry's model,
  and give the study's seed-42 numbers from results/white_circle_table.json and the fragility caveats.

## 20261211-extra-labels (registered 2026-12-11 03:41 IST, before any call): labels for the 41 judged public documents from two model families
- Question: the labelled real set is 22 US federal specimen forms. The 27 + 14 public documents of the application
  checks have field lists but no labels. Where two labellers from other model families agree, what do base and
  groundex score?
- Labellers, fixed now: google/gemini-3.1-pro-preview through OpenRouter (the label audit's model) and
  nvidia/Nemotron-3-Ultra-550b-a55b on Nebius Token Factory. Neither family wrote these documents' fields
  (gpt-oss-120b, a Claude sub-agent), judged them (DeepSeek, GLM, Kimi) or is evaluated (Mistral). Each gets
  groundex's prompt (groundex.prompt.messages) with the document and its field list, never any reply or verdict;
  temperature 0, at most 8,192 output tokens; a reply that does not parse is retried once, then counts as no answer.
- Agreed fields: both labellers null (the field is not stated), or both non-null with values that
  groundex.score.value_matches accepts. Every other field is contested and left out (counted and reported).
- Scoring, on agreed fields, from the saved replies of the application checks (no new extraction calls): a stated
  field is fully right when the value matches the agreed value and the quote passes the registered quote check
  (groundex.rewards._quoted_verbatim and _value_in_evidence); an unstated field is fully right when the reply gives
  null. Every field of a reply that does not parse counts as not fully right. No anchor requirement (these labels
  have none), so this is not the strict F1 of the 22 documents.
- Primary: the share of agreed fields fully right, base and groundex, with a paired bootstrap of the difference over
  documents (10,000 resamples, seed 7). Secondary: value accuracy on agreed stated fields, answers to agreed unstated
  fields, documents with every agreed field fully right; the 27 and the 14 separately.
- Calibration: Nemotron also labels the 22 labelled documents (Gemini's labels of them are the label audit's); the
  agreed fields there are compared with our labels.
- Cost: OpenRouter about $1.5 (stop at $8.50 of the key's usage, under the $10 cap); Nebius about $1. Reported
  whatever it shows: results/extra_labels.json, replies in runs/20261211-extra-labels/.

## 20261211-similarity (registered 2026-12-11 03:41 IST, before it runs): the measured train-to-eval similarity maximum
- Question: the contamination check reports only near duplicates found by MinHash (Jaccard 0.8 and above). What is
  the highest similarity of each evaluation document to any training document?
- Method: word 5-gram shingles (groundex.dedup.shingles), exact Jaccard of every evaluation document against every
  training document with an extraction document (the 5,841 of the 6,748 SFT rows), by sparse matrix products; and
  containment (the share of an evaluation document's shingles found in any training document). Sets: eval seeds 1-6,
  the 4,000 fresh documents, the 22 real documents, the 14 + 27 public documents and SROIE's 712 receipts.
- Reported per set: the maximum, 99th percentile and mean of each document's highest Jaccard, the most similar
  pair, and mean containment; results/similarity.json. CPU only, no cost.

## 20261211-similarity results (2026-12-11 03:48 IST)
- Run as registered (scripts/similarity_max.py; results/similarity.json): 5841 training documents (the SFT rows
  whose prompt holds a document). Highest Jaccard of each evaluation document to any training document (word 5-gram
  shingles, exact), and containment:
  - eval seed 1: max 0.0604, 99th percentile 0.045, mean 0.0091; containment mean 0.0368, max 0.4259
  - eval seed 4: max 0.0602, 99th percentile 0.0466, mean 0.0098; containment mean 0.0409, max 0.4101
  - eval seeds 1-6: max 0.0538 to 0.0604; no document at or above 0.5 in any set
  - the 4,000 fresh documents (training layouts, other seeds): max 0.487, 99th percentile 0.4225, mean 0.1041; containment mean 0.3635, max 0.8989
  - the 22 real documents: max 0.0081, 99th percentile 0.008, mean 0.0016; containment mean 0.0038, max 0.0286
  - the 14 public documents: max 0.0013, 99th percentile 0.0013, mean 0.0002; containment mean 0.0003, max 0.0028
  - the 27 public documents: max 0.0056, 99th percentile 0.0045, mean 0.0003; containment mean 0.0004, max 0.0102
  - SROIE's 712 receipts: max 0.0155, 99th percentile 0.0108, mean 0.0027; containment mean 0.0045, max 0.0294
- Reading: the evaluation seeds share almost no word 5-grams with any single training document (max 0.06): their
  layouts never appear in training, as designed. The 4,000 fresh documents, which use training layouts, reach 0.487.
  Real and public documents and SROIE stay below 0.02.

## 20261211-extra-labels results (2026-12-11 03:53 IST; corrected 05:57 IST, before publication)
- Run as registered (scripts/extra_labels.py; results/extra_labels.json; replies in runs/20261211-extra-labels/): both
  labellers answered all 41 documents (Nemotron also the 22). 101 of the 104 replies parsed on the first try; three
  (Gemini on app-37, Nemotron on pub-13 and real-0006) stopped at the 8,192-token limit and parsed on the registered
  retry. Cost: OpenRouter $2.1397 (reported), above the registered estimate of about $1.5 and far below the stop at
  $8.50 of the key's usage; Nebius $0.8337 (tokens at the catalog price). The OpenRouter key's usage went from $4.85
  to $6.99.
- Agreement: 311 of 324 fields agreed on the 27 newer documents, 163 of 168 on the 14 earlier ones.
  Calibration on the 22 labelled documents: the two labellers agree on 216 of 224 fields, and 215 of those match
  our labels (0.9954).
- Primary, fields fully right on agreed fields (base / groundex), difference with its 95% interval:
  - all 41: 342 of 474 (0.7215) / 367 of 474 (0.7743); 0.0527 (-0.044 to 0.1516)
  - the 27 newer documents: 228 of 311 (0.7331) / 214 of 311 (0.6881); -0.045 (-0.1591 to 0.0629)
  - the 14 earlier documents: 114 of 163 (0.6994) / 153 of 163 (0.9387); 0.2393 (0.1037 to 0.3987)
- Secondary: right values on agreed stated fields, base / groundex: 27 newer 227 / 212 of 249; 14 earlier 134 / 135 of
  136. Unstated fields answered: 27 newer 7 / 4 of 62; 14 earlier 1 / 0 of 27. Documents with every agreed field fully
  right: 7 / 14 of 41 (27 newer: 4 / 5; 14 earlier: 3 / 9).
- Reading: on the 14 earlier documents groundex is clearly ahead, as their first judging found; on the 27 newer ones,
  mostly of new kinds, it is not, which differs from the open judges' reading of the same replies (0.7276 against
  0.8978). Post hoc (results/extra_labels.json, posthoc), the reasons: groundex's three replies to SEC Form 4 filings
  do not parse, and every field of them counts as wrong (without those three documents: 0.7662 against 0.7698); and on
  these documents groundex's quotes run long: 48 of its answered fields carry a quote longer than the evaluation's
  200-character limit, 46 of them verbatim (2 of its 230 quotes there are not in the document, both among the long
  ones), while 54 of the base model's 249 quotes are not in the document. With only the 200-character limit lifted
  (every other rule of the quote check kept), the shares are 0.7363 against 0.8264 on the 27; on the 14 nothing
  changes. groundex does not keep to the shortest passage on documents unlike its training data.
- Corrected before publication, after a separate review: the first version of this entry said every reply parsed on
  the first try, counted all 48 long quotes as verbatim, and dropped the 4-character minimum along with the length
  limit in the post-hoc scoring; posthoc() now keeps every other rule of the quote check.

## 2026-12-11 03:56 IST: the showcase's Quote check checks whole files (D38)
- groundex/quote_check.py check_batch: one JSON-lines file of replies in any of three forms (document, fields and
  reply; a Halo row with groundex's prompt and its completions; eval replies with an items file), with totals, review
  reasons and per-row results; tests show the same verdicts as checking reply by reply.
- Corrected 2026-12-11 06:10 IST: that first version gave empty verdicts on Halo rows whose completions are chat
  messages (the format groundex.grpo_rows writes): the tests had built Halo rows from plain strings and compared
  totals only. Fixed (messages are unwrapped; a reply with a field named "content" stays a reply); new tests build
  rows with grpo_rows._row and compare every count reply by reply. The showcase loads the fixed module from the
  repository after this push.
- Lovable prompt 15: a "Check a whole file" section on the Quote check page running check_batch in the browser, with
  an example that loads groundex's replies to the 22 public specimen forms (20 with document text: 117 of 128 answered
  fields accepted, 91.4%); the Overview example shown without HTML tags (highlights mapped); the navigation no longer
  scrolls at wide screens. Checked on the preview and the live site. 4.5 credits; 43.1 of the 100 used in all.

## 20261211-cascade (registered 2026-12-11 06:10 IST, before it runs): groundex first, an API model only for what the quote check flags
- Question: the quote check needs no labels. If groundex answers every document locally and only the documents it
  flags go to an API model through OpenRouter, how close does the result come to the API model alone, how many
  documents leave the machine, and at what cost?
- Data: saved replies only, no new calls. groundex: its H100 evaluation replies on seed 4
  (runs/20261205-eval-fresh-s4/sftv3/replies-55533f0b2453.jsonl, 500 documents) and on the 22 specimen forms
  (runs/20261205-eval-b3-sftv3/sftv3/replies-real-v2.jsonl). API models: the replies of 20261210-api-references
  (runs/20261210-api-references/<model>/seed4.jsonl.gz and real.jsonl) with their recorded cost.
- Rule, fixed now: groundex.quote_check.check runs on groundex's reply. A document is escalated when the reply does
  not parse or any answered field has status review. Field-level cascade (primary): in an escalated document each
  field under review takes the API model's entry for that field, accepted and null fields keep groundex's; a groundex
  reply that does not parse is replaced whole; an API reply that does not parse leaves groundex's reply unchanged.
  Document-level cascade (secondary): an escalated document takes the API reply whole (groundex's if the API reply
  does not parse).
- Primary model: DeepSeek-V4.1-Flash (the highest document exact on the 22 specimen forms in 20261210-api-references,
  0.727, and run on seed 4). Every other model with saved replies is reported as secondary (eight on seed 4, ten on
  the 22).
- Scoring: the registered scorer (groundex.score.score_item, aggregate) on the merged replies: document exact
  (primary), strict F1 and value F1; on seed 4 also document exact on the two families never seen in training. Paired
  bootstrap over documents (10,000 resamples, seed 7) of the document-exact difference: field-level cascade minus the
  API model alone, field-level cascade minus groundex alone, document-level cascade minus the API model alone.
- Also reported: escalated documents (the share that would leave the machine), fields under review, fields taken from
  the API, and cost per document: the API's recorded cost for the escalated documents, with groundex's L4 GPU-time
  cost per document from 20261210-api-references stated separately.
- Caveats fixed in advance: seed 4 comes from groundex's own document generator; the 22 helped choose the released
  model; the L4 cost excludes loading the model; the escalation decision uses groundex's reply only, never labels.
- Reported whatever it shows: results/cascade.json, by scripts/cascade.py; CPU only, no cost.

## 20261211-cascade results (2026-12-11 06:14 IST)
- Run as registered (scripts/cascade.py; results/cascade.json): saved replies only, no cost. Every groundex reply
  parses. The quote check flags 14 of 500 seed-4 documents (0.028; 18 fields under review) and 9 of the 22
  specimen forms (12 fields).
- Primary, DeepSeek-V4.1-Flash, document exact (documents fully right in brackets):
  - seed 4: groundex alone 0.932 (466), DeepSeek alone 0.902 (451), field-level cascade 0.952 (476),
    document-level 0.95 (475). Field-level minus DeepSeek alone 0.05 (0.02 to 0.08); minus groundex alone
    0.02 (0.008 to 0.032); document-level minus DeepSeek alone 0.048 (0.018 to 0.076). On the two families never
    seen in training: 88, 92, 92 and 93 of 103.
  - the 22 specimen forms: groundex alone 0.4545 (10), DeepSeek alone 0.7273 (16), field-level cascade
    0.6364 (14), document-level 0.7273 (16). Field-level minus DeepSeek alone -0.0909 (-0.3182 to 0.1818); minus
    groundex alone 0.1818 (0.0455 to 0.3636); document-level minus DeepSeek alone 0.0 (-0.1818 to 0.1818).
  - strict F1 / value F1: seed 4 groundex 0.9932 / 0.9962, DeepSeek 0.9887 / 0.9896, field-level
    0.996 / 0.9968; the 22: groundex 0.8822 / 0.9293, DeepSeek 0.9632 / 0.9699, field-level
    0.9428 / 0.9428, document-level 0.9527 / 0.9595.
- Cost per document, the API part: seed 4 $0.0000088 for the cascade against $0.0003192 for DeepSeek on every
  document; the 22: $0.0001691 against $0.0003516. groundex's own L4 GPU time ($0.0004709 per seed-4
  document, $0.0009176 per form, without loading the model) comes on top, so on both sets the cascade costs more than calling DeepSeek for every document ($0.00048 against
  $0.00032 per seed-4 document, $0.00109 against $0.00035 per form); what it saves is documents sent out: 13 of 22 forms and
  486 of 500 seed-4 documents stay on the machine.
- Secondary models: with each of the eight models run on seed 4 the field-level cascade reaches 0.946 to 0.954, above
  groundex alone with every interval's lower end above 0. On the 22 the field-level cascade ranges 0.5 to 0.6364 and
  the document-level 0.4091 to 0.7273, following the API model's own accuracy.
- Reading: the label-free quote check works as a router. On generated documents it sends 3% of documents out and the
  combination beats both models alone. On the specimen forms, where groundex's unflagged values can still be wrong
  (the registered quote check accepted 7 of its 9 wrong values), sending the whole flagged document matches the API
  model alone (16 of 22) while swapping only the flagged fields does not (14 of 22). As registered: seed 4 comes from
  groundex's own generator, the 22 helped choose the released model, and 22 documents give wide intervals.
- Notes from a separate review (before publication): the registration's counts of secondary models (eight on seed 4,
  ten on the 22) include DeepSeek; the rule was registered before the cascade ran but after both models' replies
  had been scored in 20261210-api-references; of the 7 wrong values the quote check accepted on the 22 (of 9
  wrong values in all), 4 sit in flagged forms, where swapping only the flagged fields keeps them, and 3 in forms
  the check did not flag; scripts/cascade.py now merges only escalated documents, as the showcase does (rerun
  byte-identical).

## 2026-12-11 06:22 IST: the cascade on the showcase (D40)
- groundex/quote_check.py gains route and merge_flagged (the registered cascade's rule, moved from scripts/cascade.py;
  the rerun gives a byte-identical results/cascade.json), cascade_text and messages_text for the showcase; a test
  covers routing, merging and the page helpers. Not an experiment: no new measurement.
- Built with Lovable prompts 16 and 17 (4.6 credits; 47.7 of 100 in all) and published: a Lovable Cloud route accepts
  only groundex's exact prompt and sends it to DeepSeek-V4.1-Flash through OpenRouter (temperature 0, at most 2,048
  tokens, reasoning off; 50 requests a day, 500 in all). Tested live on the Quote check page with the base model's
  example: three flagged fields, DeepSeek's three quotes accepted, $0.00041595 for the request.

## 20261211-wc-router (registered 2026-12-11 06:50 IST, before any White Circle call): White Circle as a second router for the cascade
- Question: the quote check cannot see a wrong value whose quote is verbatim (it accepted 7 of groundex's 9 wrong
  values on the 22 specimen forms). White Circle's four grounding policies (configs/whitecircle_policies.json:
  value_support, field_match, unstated_field, missed_field) judge the reply against the document. Do they flag the
  documents the quote check misses, and does routing on either check bring the cascade above the API model alone?
- Data: groundex's H100 replies on the 22 specimen forms and on seed 4 (500), as in 20261211-cascade, and
  DeepSeek-V4.1-Flash's saved replies (20261210-api-references). White Circle checks every non-empty groundex reply
  once with all four policies (modal_jobs/whitecircle_jobs.py::run_score_detail: one request per reply, the prompt
  folded as in training, Halo's own scorer). A reply whose check still errors after the retries counts as not
  flagged; the count is reported. The policies are used as they are (written for the 20261209 study).
- Routers, all without labels: (1) the quote check (groundex.quote_check.route, as in 20261211-cascade); (2) White
  Circle: any policy flags the reply; (3) either. A routed document is sent whole to the API model (its saved reply;
  groundex's when that reply does not parse), because White Circle's verdict is per reply, not per field.
- Primary: router (3) with DeepSeek-V4.1-Flash, document exact on the 22 and on seed 4, against DeepSeek alone and
  against router (1) with whole documents (the 20261211-cascade secondary); paired bootstrap over documents (10,000
  resamples, seed 7).
- Secondary: router (2) alone; documents sent out per router; for each router, from the labels, how many of
  groundex's not fully right documents it flags and how many flagged documents are not fully right; each policy's
  flag count; the API cost of the routed documents; the other API models with saved replies.
- Caveats fixed in advance: as in 20261211-cascade (seed 4 is groundex's own generator; the 22 helped choose the
  released model and DeepSeek; groundex's replies and DeepSeek's had already been scored).
- Cost: about 522 White Circle requests ($1.31 to $5.22 at the list price of $0.0025, by request or by policy; the
  credits cover it, cap $100), Modal CPU under $0.2. Reported whatever it shows: results/wc_router.json, by
  scripts/wc_router.py; verdicts in runs/20261211-wc-router/.

## 20261211-wc-router results (2026-12-11 06:57 IST)
- Run as registered (scripts/wc_router.py; results/wc_router.json; verdicts in runs/20261211-wc-router/): White Circle
  checked all 22 + 500 groundex replies, 0 errors (its usage counter: 3,677 message checks in 30 days, up from 3,153
  on 2026-12-09; $0 billed; about $9.2 at the list price of $0.0025 a check). Policy flags on the 22: value_support 4, field_match 5,
  unstated_field 9, missed_field 2; on seed 4: value_support 10, field_match 20, unstated_field 50, missed_field 16.
- Routers on the 22 (groundex is not fully right on 12): quote check sends 9, flags 8 of the 12 not fully right, 8 of its 9 flags on them;
  White Circle sends 9, flags 8 of the 12 not fully right, 8 of its 9 flags on them; either sends 12, flags 10 of the 12 not fully right, 10 of its 12 flags on them.
  Flagged by White Circle only: real-0001, real-0013; by the quote check only: real-0005, real-0009; by neither: real-0003, real-0021.
- Primary, DeepSeek-V4.1-Flash, routed documents sent whole, document exact on the 22: either 0.8182 (18), White
  Circle 0.8182 (18), quote check 0.7273 (16), DeepSeek alone 0.7273 (16), groundex alone
  0.4545 (10). Either minus DeepSeek alone 0.0909 (0.0 to 0.2273); either minus the quote check
  0.0909 (0.0 to 0.2273); White Circle minus DeepSeek alone 0.0909 (-0.0909 to 0.2727). Strict F1: either
  0.9667, quote check 0.9527, DeepSeek alone 0.9632.
- Seed 4 (groundex not fully right on 34 of 500): quote check sends 14, flags 14 of the 34 not fully right, 14 of its 14 flags on them;
  White Circle sends 66, flags 22 of the 34 not fully right, 22 of its 66 flags on them; either sends 71, flags 27 of the 34 not fully right, 27 of its 71 flags on them. Document exact: either
  0.948 (474), White Circle 0.938 (469), quote check 0.95 (475), DeepSeek alone 0.902 (451).
  Either minus DeepSeek alone 0.046 (0.024 to 0.068); either minus the quote check -0.002 (-0.02 to 0.016).
  On the two families never seen in training: either 97, quote check 93, DeepSeek alone
  92, groundex alone 88 of 103.
- API cost per document of the routed documents with DeepSeek: the 22 $0.0002184 (either) against
  $0.0001691 (quote check); seed 4 $0.0000462 against $0.0000088.
- Secondary models: on the 22, the either router scores at least as high as the model alone with 9 of 9, but against
  the quote check alone it loses one form with 7 of the 9 other models (Claude Haiku 5.5 gains one, Gemini 3.8 Flash
  ties). On seed 4 it is below the quote check alone with all eight models, by -0.002 with DeepSeek and significantly
  with five (Qwen3.5-9B -0.06, -0.082 to -0.038; Mistral Small -0.046, -0.068 to -0.026; gpt-oss-120b -0.034; Llama 4
  Scout -0.032; GPT-5.6 Luna -0.026).
- Reading: White Circle's check is not a good router here. Its API receives every document (the prompt with the
  document, and the reply), so routing on it gives up the local-first point: the counts of documents sent are
  documents sent to the API model. With DeepSeek it adds two forms the quote check does not flag, real-0001 and
  real-0013, two of the three forms where groundex left a stated field empty (the quote check never checks a null;
  White Circle's unstated_field policy also flagged both, which the labels do not support, and its verdicts do not
  name fields): 18 against 16 of 22, within noise (the interval reaches 0 and the gain rests on two forms). With seven
  of the other nine API models it loses a form against the quote check alone, and on seed 4 it is below the quote
  check with every model; there its missed_field policy flagged 16 replies, 2 of the 6 that left a stated field empty.
  On seed 4's two never-trained families either gives 97 against 93 of 103 (quote check), on the other eight 377
  against 382 of 397. Neither check flagged real-0003 (the billing office taken as the seller and the payee's address
  as the buyer's) or real-0021 (the pick-up location taken as the merchant's address). White Circle's list price,
  $0.0025 a check, is about seven times DeepSeek's whole cost per form ($0.000352); $0 was billed under the
  hackathon's credits. The cascade keeps the quote check as its router.
- Corrected before publication, after a separate review: the first version of this reading called the router a gain,
  did not say that White Circle sees every document, compared the other models only with the API model alone, and
  misdescribed real-0003 and real-0021; scripts/wc_router.py now also counts a verdict that carries an error as not
  flagged (none here).

## 2026-12-11 08:07 IST: groundex served from Modal for the showcase's Try it page (D42; revised twice after separate reviews, last at 10:12 IST)
- modal_jobs/serve.py (app groundex-serve, deployed): the released checkpoint (/vol/ckpt/sft-v3/merged) with vLLM 0.32
  on one L4, the evaluation's chat template, greedy decoding, at most 2,048 output tokens and the 16,384-token window.
  Unlike the evaluation (vllm serve on an H100, many requests in flight) it runs one request at a time through vLLM's
  offline engine, in eager mode (with CUDA graphs the L4 had too little memory left for the window: 1.97 GiB of KV
  cache against 2.12 GiB needed, from the failed deploy's log; results/runs/20261211-serve/notes.md), so a reply can differ from the evaluation's in rare
  tokens. At most one GPU container, scaled to zero after 120 idle seconds. Not an experiment: the setup, measured.
- A CPU front (one container, up to 32 requests at once) checks a shared key before it reads a request, then the
  input (characters, field lines, and prompt tokens with the checkpoint's own tokenizer: at most 14,272) and the caps,
  counted under a lock (extraction 20 a day and 100 in all, warm-up 10 a day and 40 in all; no new GPU work after
  2026-12-31); it starts the GPU call and answers with its id, and the caller polls (each poll waits at most 20 s).
  Only ids it issued are answered. A cancel terminates the GPU container, so an interrupted request cannot leave its
  reply in the engine for the next one, and any engine result other than exactly one reply is refused.
- Worst case, if every request starts cold and runs to 2,048 tokens (about 100 s to start, 131 s to generate at about
  15.6 tokens a second, 120 s idle) and every warm-up wakes the GPU: about 2.6 L4-hours (about $2.1) a day and about
  12.2 L4-hours (about $10) in all, at about $0.80 an hour.
- Revised twice: the first version kept each request open, and a cold request through the showcase was cut off by the
  hosting in front of the server route (524 after 129.5 s, in the first review's test; notes.md); the second review found that a
  cancel could leave a request in the engine whose reply the next request would get, that the caps were counted
  without a lock, that input was limited only by characters and that any call id was answered. All fixed as above.
  The usage counters (23 extractions and 4 warm-ups, all of them tests) were cleared at 09:48 IST. A daily CPU
  function reads the "in all" counters so they do not expire (a modal.Dict entry lapses after seven idle days).
- Measured by scripts/serve_check.py (results/runs/20261211-serve/direct-test.json): refusals (no key 401, a bad field
  line 400, a prompt over the token limit 400, an unknown call id 404) in 5.9 s, with no GPU work; cold,
  135.9 s from the request to the result (generation began 101.3 s after the call, while a GPU was found,
  the container started and the model loaded, 68.8 s of it loading; 32.51 s to generate); warm, 28.3 and 28.2 s; a
  request cancelled while generating, then the next request: a fresh container, 140.0 s, its own reply. All four
  replies are byte-identical to the H100 evaluation's (their SHA-256 hashes are in the file).
- Through the published Try it page (a Playwright check, results/runs/20261211-serve/page-test.json), on the preset
  "EPA sample leave and earnings statement" (a public specimen form): cold, 151 s from Run to the result (the page
  sends its warm-up when it opens; Run was pressed 8 s later; generation began 94.58 s after the call; 42.38 s
  to generate); warm, 48 s (41.73 s to generate). No fallback.
- The showcase (Lovable prompts 20 to 23, 12.6 credits; 61.6 of 100 in all) starts, polls and cancels the call
  through Lovable Cloud server routes with their own caps (20 a day and 100 in all, counting accepted requests only, and
  10 a day per address; warm-ups 10 a day, and 4 a day per address; addresses kept only as salted hashes), warms the endpoint
  when the Try it page opens, and falls back to the demo Space on a refusal, a failure or after 280 s. The Try it presets now
  carry the evaluation's enum options (explorer/examples.json).

## 20261211-business-docs (registered 2026-12-11 14:50 IST, before any search): public business documents of the kinds groundex is built for, labelled where two model families agree
- Why: beyond the 22 specimen forms, the real-document evidence is 41 public documents, mostly US federal notices and
  statements of kinds the model never trained on (groundex ahead within noise; behind on the 27 newer ones). Its stated
  use is business documents such as invoices, payslips, statements and receipts. This check adds public documents of
  those kinds, labelled as in 20261211-extra-labels. A lead here speaks to the stated use, not to new kinds.
- Documents: Firecrawl search with the 30 queries in runs/20261211-business-docs/queries.txt (committed with this
  registration; invoices, receipts, pay stubs, bank, card and mortgage statements, utility, phone and medical bills,
  purchase orders, insurance claims, leases, offer letters, lab reports), 5 results each; candidates scraped with
  Firecrawl (Markdown; PDFs up to 10 pages) in the order the searches return them. Usable, as in 20261210-apps-panel: the
  definer says the scrape holds a filled document (values, not a blank template, placeholders or a guide), it is not
  image-only, at most 30,000 characters, not one of the 22 or the 41, and not a near-duplicate of a training document
  (MinHash over word 5-grams, Jaccard 0.8). The first 30 usable documents are kept. No document is chosen or dropped by
  looking at a model's reply or a label.
- Fields: openai/gpt-oss-120b on Token Factory writes 12 fields per document (10 stated, 2 not) with the definer prompt
  of 20261210-apps-panel (scripts/apps_panel.py define); every reply is published.
- Replies: base model and groundex on Modal with the evaluation's serving settings (modal_jobs/eval_vllm.py; greedy;
  at most 2,048 output tokens), served as mistralai/Ministral-3-8B-Instruct-2512-BF16 and trebell/ministral3-8b-groundex.
- Labels: Gemini 3.1 Pro (OpenRouter) and Nemotron-3-Ultra (Token Factory) with groundex's prompt, temperature 0, one
  retry when a reply does not parse; a field counts when both give null or matching values (scripts/extra_labels.py,
  the same rules).
- Primary: fields fully right on agreed fields (value matches and the quote passes the registered quote check; null for
  an unstated field), base against groundex, with a paired bootstrap over documents (10,000 resamples, seed 7).
  Secondary: right values on agreed stated fields; unstated fields answered; documents with every agreed field fully
  right; the 30 pooled with the 41 (71 documents).
- Caveats fixed in advance: the kinds are ones the model trains on (other layouts and sources); online samples are often
  vendor templates with invented values; the labels come from models, not people.
- Cost: Firecrawl about 100-250 credits; Token Factory about $1-2; OpenRouter about $1.5, stopping at $9.50 of the key's
  usage (cap $10); Modal about $1 (two runs on one H100). Reported whatever it shows; base-vs-model points go in the
  manifest.

## 20261211-seed1234 (registered 2026-12-11 15:11 IST, before it runs): the main page's suggested seed, run by us
- Why: the main page's "Check it yourself" block suggests `--seed 1234`, a seed we never ran. Running exactly that
  evaluation lets the page give the numbers the command should reproduce.
- Run: base model and groundex on eval seed 1234, 500 documents, with the evaluation every reported seed uses
  (modal_jobs/eval_vllm.py: the generator, vLLM 0.32.0, greedy, at most 2,048 output tokens, the same scorer), served as
  mistralai/Ministral-3-8B-Instruct-2512-BF16 and trebell/ministral3-8b-groundex, one H100 each.
- Reported: every field right, strict F1 and unstated fields answered for both, whatever they show; the points go in
  the manifest. Cost: about $1 of Modal.

## 20261211-seed1234 results (2026-12-11 15:19 IST)
- Run as registered (results/runs/20261211-seed1234/: summaries, metrics, replies and vLLM logs). Every field right:
  base 0.56 (280 of 500), groundex 0.908 (454 of 500). Strict F1 0.9306 / 0.9925; value F1 0.9801 / 0.9961; unstated
  fields answered 2.89% / 1.13%; replies that parse 0.998 / 1.0. groundex is a little below its range on seeds 1 to 6
  (0.920 to 0.934) and answers more unstated fields than on seed 4 (0.62%). Modal: two H100 runs, about $1.

## 20261211-nebius-usage: recorded tokens replace the Nebius estimate (2026-12-11 16:13 IST; accounting, no new calls)
- The rewrites (1,036 sent and their two pilots, 31 calls) saved every reply with its token usage. At Token Factory's
  catalog prices of 2026-12-11 (GET /v1/models?verbose=true; cached prompts not discounted, so an upper bound) they
  cost $3.50: Qwen3.8-27B $2.47, DeepSeek-V4.1-Flash $0.77, gpt-oss-120b $0.25 (1,067 calls). The earlier figure, about
  $2.0 to $2.1, was a sum of per-call estimates and was low. With the three checks' own recorded costs ($6.37, $2.37,
  $0.83) the Nebius total is about $13.1 (results/nebius_usage.json, scripts/nebius_usage.py). The 657 reworded field
  definitions (20261207-evidence) saved no token counts and are not in it.
- From the day panel's notes on the pages: the Firecrawl row now says two Claude sub-agents' web searches found the 24
  specimens (Firecrawl scraped them); the OpenRouter spend is itemised ($2.48 for the Claude Sonnet 5.5 references,
  about $0.1 for pilots and the showcase); gpt-oss-120b is listed as an OpenRouter API reference too.

## Lovable usage reading (2026-12-11 19:03 IST; accounting)
- The workspace's usage report (Settings, Usage details, last 30 days) lists 93.7 credits, all on the Groundex Results
  Atlas project, 10.6 of them covered by the free allowance. Lovable's documentation: "build and chat usage appear
  together under Build credits, and Cloud, AI gateway, connector, and workflow usage under Run credits", so the figure
  includes the Cloud server routes and database. The pages' earlier 61.6 credits was read from the remaining balance
  and left out the daily and free-allowance credits. The 2026-12-11 diagram and Try it note corrections (p24) cost
  1.5 credits (36.9 left in the balance).

## 20261211-prompt-similarity (registered 2026-12-11 19:06 IST, before it runs): the same maximum on whole prompts
- Question: a near-duplicate check may compare whole prompts rather than documents. The system prompt is the same in
  every row, and field lists are shared by design within the eight training families. How similar is each evaluation
  prompt to the nearest training prompt?
- Method: as 20261211-similarity (word 5-gram shingles, exact Jaccard by sparse matrix products, containment, the same
  5,841 training rows and the same sets: eval seeds 1-6, the 4,000 fresh documents, the 22 real documents, the 14 + 27
  public documents, SROIE's 712 receipts), on two units: (a) the user message, the field list and the document as the
  evaluation builds it (groundex.prompt.messages), against the training rows' user messages; (b) the system and user
  messages together.
- Reported per set and unit: maximum, 99th percentile and mean of each prompt's highest Jaccard, prompts at or above
  0.5 and 0.8, the most similar pair, mean and maximum containment; results/prompt_similarity.json. Reported whatever
  it shows. CPU only, no cost.

## 20261211-prompt-similarity results (2026-12-11 19:08 IST)
- Run as registered (scripts/similarity_max.py --unit user --unit prompt; results/prompt_similarity.json; log in
  results/runs/20261211-prompt-similarity/run.log), against the 5841 training rows with a document. The document unit
  of the same script reproduces the published eval-seed-1 entry of results/similarity.json exactly.
- User message (instructions, field list, document): eval seeds 1-6 max 0.5317 to 0.5621, 99th percentile 0.5194 to
  0.5277, mean 0.3632 to 0.3779; 20 to 30 of each seed's 500 prompts at or above 0.5, none at or above 0.8. The 4,000
  fresh documents: max 0.5883, 251 at or above 0.5. Real 22: max 0.5359 (2 at or above 0.5); public 14 and 27: max
  0.2852 and 0.3776; SROIE 712: max 0.495.
- System and user messages together: eval seeds 1-6 max 0.5516 to 0.5855, 50 to 68 of 500 at or above 0.5, none at
  or above 0.8; the 4,000 fresh documents max 0.6068 (584 at or above 0.5); real 22 max 0.5529; SROIE max 0.534.
- Reading: every prompt carries the same instructions (and the same system prompt), which sets a floor under any
  pair; the field lists add more within a family. No evaluation prompt in any set reaches 0.8, the Jaccard threshold of
  our MinHash check (groundex.dedup), so a near-duplicate check on whole prompts at that threshold flags none. The
  documents alone stay at most 0.0604 (20261211-similarity).

## 20261211-real-rebuild-v2 (registered 2026-12-11 20:02 IST, before it runs): the pointer rebuild on Firecrawl's v2 API
- Why: the published rebuild check (20261205-real-rebuild: real-0004 rebuilt and verified) ran on Firecrawl's v1 API,
  which stopped working on 2026-12-10 at 15:00 UTC [corrected 2026-12-12: it read "which Firecrawl retired on
  2026-12-11"; the date is Firecrawl's, from its v1-to-v2 migration page]; groundex.real now calls v2, whose PDF text
  can differ between runs.
- Run: `python -m groundex.real rebuild --items <published real/items.jsonl> --out <scratch file>` (scrapes real-0004
  again; real-0010 stays out as before). Reported whatever it shows; the pages say what holds now. A few credits.

## 20261211-real-rebuild-v2 results (2026-12-11 20:05 IST)
- Run as registered (log: results/runs/20261211-real-rebuild-v2/rebuild.log): real-0004 rebuilt and verified on
  Firecrawl's v2 API (757 characters, the published SHA-256); real-0010 left out as before (its text changed after
  scoring); 21 rows. 1 credit (team balance 10,125 -> 10,124). The pages now say the rebuild was re-checked on v2.

## 20261211-business-docs: status (2026-12-11 20:05 IST; paused, reported as it stands)
- Done: Firecrawl search with the 30 registered queries (150 results; 134 URLs not among the 63 earlier source
  documents); the first 38 of 60 planned scrapes; gpt-oss-120b (the definer) on those 38: 5 usable specimen
  documents (2 invoices, 1 GST tax invoice, 1 freight invoice sample, 1 payroll pay stub). The rest were blank
  templates, template galleries or descriptions of documents.
- Stopped: Claude Code stopped the scrape process while the machine was short of memory, and it has not been
  restarted. No model has been run on these documents, nothing was labelled, and no result exists yet.
- At the observed rate (5 usable of 38) the 134 candidates would give about 17 documents, short of the registered 30.
  If the check is resumed it is reported in full; otherwise this is its final status.
- Spend so far: Firecrawl's team balance fell by 131 credits between 2026-12-10 19:08 and 2026-12-11 15:21 IST
  (10,256 -> 10,125), a window that holds these 30 searches and 38 scrapes and any showcase fetches; Nebius $0.05 for
  the definer (41 calls' recorded tokens, 227,348 prompt and 29,143 completion, at catalog prices).

## 20261211-wc-earlystop (registered 2026-12-11 20:09 IST, before it runs): White Circle's monitor as an early-stop rule
- Why: in the monitored seed-42 retrain of arm B3 (20261209-wc-monitor), White Circle's missed-field policy flagged
  3.0% to 4.4% of replies at every checkpoint while replies stayed valid, then 10% at step 272, where the retrain began
  to break (valid replies 91.4%, then 77.4% and 78%). A judge of our panel suggested using that signal to stop
  training. This tests the stopped checkpoint on sets the study never used.
- Rule, fixed now from the published monitor results only (results/wc_monitor.json): keep the last checkpoint before
  the first one whose missed-field flag rate is more than twice the starting checkpoint's (0.034, so above 0.068).
  On the published rates this keeps step 238 (0.042; step 272 has 0.100).
- Models, served as the monitor served them (vLLM 0.32.0, the SFT v2 start as the base and each checkpoint as a LoRA
  adapter, greedy, at most 2,048 output tokens, the evaluation's scorer, modal_jobs/wc_monitor.py): the start, B3 at
  step 238 (the rule's pick) and A at step 238 (the same step without the policy).
- Sets: eval seeds 4, 5 and 6 (500 each; /vol/data/eval/eval-s<k>-n500.jsonl), which no study run or decision used;
  and, as a secondary set already used by the study and the checkpoint choice, the 22 specimen forms (real-v2).
- Reported per set and pooled over seeds 4 to 6: every field right, unstated fields answered, stated fields left
  empty, valid replies and strict F1; paired 95% bootstrap intervals (by item, 10,000 resamples, seed 7) for B3-238
  minus the start and B3-238 minus A-238 on every field right and on the share of unstated fields answered, pooled over
  seeds 4 to 6. Reported whatever it shows; the released model does not change. One H100 for about 40 minutes
  (about $3); no White Circle call (the rule reads the published flag rates).

## 20261211-wc-earlystop results (2026-12-11 20:28 IST)
- Run as registered (modal_jobs/wc_monitor.py::earlystop, one H100, 20:10-20:22 IST; replies, scored files and
  metrics in results/runs/20261211-wc-earlystop/; scripts/wc_earlystop.py -> results/wc_earlystop.json). The rule,
  recomputed from results/wc_monitor.json, keeps step 238 (start's missed-field flag rate 0.034, threshold 0.068; step
  272 has 0.1). The items are the published files (seed 4's SHA-256 matches eval-s4.jsonl).
- Pooled over seeds 4 to 6 (1,500 documents each), start / B3-238 / A-238: every field right 0.9247 / 0.896 /
  0.8907; unstated fields answered 0.89% / 0.58% / 2.7% (of 2,921 unstated fields); stated fields left empty 19 / 91 /
  6; valid replies 100% / 99.87% / 99.93%; strict F1 0.9935 / 0.9916 / 0.9908.
- Paired by item (10,000 resamples, seed 7): B3-238 minus A-238: unstated answered -0.0212 (95% CI -0.0268 to
  -0.016), every field right +0.0053 (-0.0113 to 0.022). B3-238 minus the start: unstated answered -0.0031 (-0.0056 to
  -0.0007), every field right -0.0287 (-0.0427 to -0.0153).
- Per seed, every field right (start / B3-238 / A-238): seed 4 0.936 / 0.904 / 0.892; seed 5 0.91 / 0.896 / 0.872;
  seed 6 0.928 / 0.888 / 0.908. The 22 specimen forms (secondary; used before): 0.3182 / 0.4545 / 0.4091, unstated
  answered 4.05% / 0% / 12.16%, one B3 reply not valid (95.45%).
- Reading: on documents the study never used, the same training without the policy (A) answers three times as many
  unstated fields as the start, and with White Circle in the reward (B3, stopped by White Circle's monitor before its
  retrain broke) it answers fewer than the start. Both trained arms lose about three points of every field right
  against the start, B3 by leaving more stated fields empty; neither is better than the released model (seeds 4 to 6:
  0.932 / 0.926 / 0.932). The released model does not change. Modal: one H100 for 12 minutes.

## 20261211-row-audit (registered 2026-12-11 20:31 IST, before it runs): 100 training rows read for defects; the quote check on
## every extraction row
- Why: the organisers' judges read 100 training rows, and a judge of our panel suggested publishing our own reading
  with a defect count. No person can do it within this entry's rules, so a Claude sub-agent reads them, and the pages
  say so.
- Sample: 100 of the 6,748 released training rows (groundex-data sft/train.jsonl), drawn uniformly without
  replacement with numpy default_rng(7); the indexes and the rows are published with the results.
- Reading: for each row, its system, user and assistant messages, and one verdict: ok, or a defect of one kind:
  (1) an answered value the document does not support or that is wrong for the field's description; (2) a quote that
  is not verbatim in the document or does not contain the value; (3) a stated field answered null, or an unstated
  field answered; (4) a document that is garbled, contradicts itself or carries generation or rewriting artefacts
  (such as notes); (5) for a general row (no document), a wrong or poor answer; (6) other. One line of reason each.
- Mechanical check: groundex's quote check (groundex.quote_check.check) on the answer of every extraction row: the
  answered fields it accepts and the ones it would send to review, with reasons.
- Reported whatever it shows: defect counts by kind with row indexes and reasons, and the quote-check counts
  (results/row_audit.json, scripts/row_audit.py). No model call beyond the sub-agent.

## 20261211-row-audit results (2026-12-12 00:23 IST)
- Run as registered (scripts/row_audit.py; results/row_audit.json; the sample and the reader's verdicts in
  results/runs/20261211-row-audit/). Reader: a Claude sub-agent, not a person.
- Quote check on every extraction row: all 5,841 answers parse; 59,000 of 59,001 answered fields are accepted (a
  verbatim quote that carries the value); one is sent to review (a quote shorter than 4 characters, row 6328).
- Reading of the 100 sampled rows (88 extraction, 12 general): 81 ok, 19 defects. Kinds 1 to 3 (a wrong value, a bad
  quote, a wrong null): none; the reader checked every quote by script and by hand.
  - Kind 4, a document that contradicts itself: 11, all with correct answers. 9 come from one generator flaw: the
    scan, forward and mailbox stamps take random dates, which can fall before the document they carry (rows 283,
    1440, 2484, 3425, 3448, 5419, 5547, 5817, 5968). The others: an invoice whose subtotal and VAT do not add up to its
    total (4681) and a lab report "reported" a day before it was "received" (5298).
  - Kind 5, a wrong or poor general answer: 8 of the 12 general rows, every long one (invented facts in an essay and
    a history answer, wrong sums in a business plan, contradictions in recipes, ignored length or format requests);
    the 4 short maths rows are right. The general rows are the base model's own answers (self-distilled through
    Mistral's API to keep its other skills), so their errors are the base model's own.
- Not changed: training on these rows already happened, and the generator is part of the evaluation, which stays
  as it is; the stamp-date flaw affects no label.

## 20261212-serve-snapshot (registered 2026-12-12 03:47 IST, before it runs): GPU memory snapshots for the Try it endpoint
- Why: the showcase's Try it page took 151 s from Run on a cold endpoint (generation began 95 s after the call; the
  model container's own load was about 69 s) and 48 s warm, on one L4 (20261211-serve). Modal's GPU memory snapshots
  (alpha) restore a container with the engine already initialised; vLLM's sleep mode keeps the weights in CPU memory
  inside the snapshot. An A10G (24 GB, like the L4, with twice its memory bandwidth) should generate about twice as fast.
- Check: modal_jobs/serve_snapcheck.py, a deployed copy of serve.py's model class (same checkpoint, vLLM settings and
  greedy decoding) with snapshots and sleep mode, on an A10G; scripts/serve_snapcheck.py makes 5 cold starts, then the
  three seed-4 documents of scripts/serve_check.py cold and then warm, comparing each reply with the H100 evaluation's.
  If the A10G snapshot fails, the same check runs without snapshots.
- Rule, fixed now: serve.py adopts the change if a cold start (call to reply) on the three documents averages at
  least 30% below the 20261211-serve direct test's first document (135.9 s) and every reply scores as the H100
  evaluation's reply does; otherwise serve.py stays as it is. Either way the result is reported here.
- Cost: about $0.3 of A10G time; the check app is stopped afterwards.

## 20261212-serve-snapshot results (2026-12-12 04:08 IST)
- Ran as registered (results/runs/20261212-serve-snapshot/check-a10g.json). Five starts of the A10G check app: 87.5 s
  (first boot, a snapshot made), 1.1 s (the container had not yet scaled down), 174.8 s (a second snapshot made),
  199.5 s (the one restore from a snapshot), 89.9 s (a fresh boot). The engine's own start before each snapshot was
  52.2 to 58.0 s (69 s on the L4); waking it after the snapshot took 1.2 to 2.6 s.
- Cold documents (call to reply): 95.3, 241.4 and 112.5 s, mean 149.7 s, 10% above the L4 direct test's 135.9 s. None
  of the three was a snapshot restore. Warm on the A10G: 18.6, 13.4 and 13.4 s (the L4 direct test: 28.3 and 28.2 s);
  generation 26.5 tokens a second on the first document (15.6 on the L4). All six replies are identical to the H100
  evaluation's replies and fully right.
- Rule: not met (cold starts were not 30% faster; they were slower on average). serve.py is unchanged: one L4, no
  snapshots. The check app is stopped. Modal's guide says GPU snapshots do not speed up loading weights from storage
  and that several cold starts are needed to make them; here the one restore was slower than a fresh boot.

## 20261212-wc-<redacted> (registered 2026-12-12 05:09 IST, before training): the early-stop rule, fixed first
- Why: 20261211-wc-earlystop set its rule after seeing the monitor's results, so it tested one checkpoint, not the rule.
  Here the same rule is fixed before a fresh B3 retrain is trained or sampled, and applied to it unchanged.
- Training: arm B3 with the study's rows and recipe unchanged (/vol/data/grpo/r1-b3-340/train.jsonl,
  configs/grpo-ministral3-8b-lora.yaml, from the SFT v2 start), training seed 2026 (never used by the study), a LoRA
  adapter every 34 steps (steps 34 to 340), no merge: run grpo-b3-mon-s2026 (modal_jobs/train_grpo.py, extra arguments
  --save_steps=34 --save_total_limit=12 --seed=2026).
- Monitor, as 20261209-wc-monitor: the start and every checkpoint answer the same 500 probe items (vLLM 0.32.0, the
  start served with each checkpoint as a LoRA adapter, greedy, 2,048 output tokens, 16,384-token window); White
  Circle's four policies score each distinct reply as there (modal_jobs/whitecircle_jobs.py::score_detail).
- Rule, fixed now (scripts/wc_earlystop.py rule_step, the rule of 20261211-wc-earlystop): keep the last checkpoint
  before the first one whose missed-field flag rate is more than twice the start's; the start's rate is the one
  20261209-wc-monitor measured (3.4%, so the threshold is 6.8%). If no checkpoint passes it, keep step 340.
- Test, on eval seeds 4, 5 and 6 (1,500 documents the study never used): the start, the kept checkpoint and the run's
  last checkpoint (340), served the same way. Measures: every field right, unstated fields answered, stated fields
  left empty, valid replies; paired bootstrap over documents (10,000 resamples, seed 7).
- Questions, fixed now: (1) Are at least 99% of the kept checkpoint's replies valid? (2) Does it answer fewer unstated
  fields than the start (paired difference and its 95% interval)? (3) Is the last checkpoint worse than the kept one
  (valid replies below 95%, or more unstated fields answered, or fewer documents with every field right)?
- Cost: about $3 of H100 training, $1.5 sampling and $1 testing on Modal; about 500-1,000 White Circle checks ($0
  billed). Reported whatever it shows; base-against-checkpoint points go in the manifest, labelled.

## Platform usage readings (2026-12-12 05:06-05:33 IST; accounting, no new calls)
- Modal: the billing report through 2026-12-11 (Modal's days are UTC): $130.67 metered on the entry's apps (credits,
  and Modal's free allowance for network egress, $1.77 of it), $0 billed; 163 app runs, 128 matched to a run folder ($130.00) and 35 small ones not ($0.66: three
  evaluations of 2026-12-07 whose logs were not kept, the demo's cost-guard cron, CPU jobs). The ids of two 12-11 apps
  whose logs were not kept (the early-stop test, the snapshot check) are taken from the report into their run
  folders. results/runs/20261212-modal-usage/report.json, results/modal_usage.json (scripts/modal_usage.py).
- OpenRouter: the key's usage $6.9911 at 05:06 IST, split by the logged readings: $2.48 by 2026-12-05 (Claude Sonnet
  5.5 references and the dropped Mistral Large 4.0 attempt, about $0.70 of it), $0.79 to 2026-12-10 18:46 (the blind
  labelling of the 22), $1.58 the ten-model comparison, $2.14 the labels for the 41, $0.0011 since (the showcase's
  requests). results/openrouter_usage.json (scripts/openrouter_usage.py).
- Firecrawl: the team's balance 10,124 of 11,000 at 05:06 IST, 876 credits used: 728 for the evaluations to
  2026-12-10 13:05, 16 for the first tests of the showcase's fetch, 131 for the paused 20261211-business-docs check and
  showcase fetches, 1 for the rebuild re-check; none since. results/firecrawl_usage.json (scripts/firecrawl_usage.py).
- Nebius Token Factory: $13.1182 for the calls whose tokens were recorded, at catalog prices, now including the paused
  business-documents check's field writer (41 calls, 227,348 prompt and 29,143 completion tokens, $0.0516; its replies
  published in results/runs/20261211-business-docs/definer-replies.jsonl). results/nebius_usage.json.
- Lovable: the usage report at 05:19 IST: 98 credits in the last 30 days, all on the showcase, 32.6 left.
  results/runs/20261212-lovable-usage/ (reading.json and a screenshot of the two panels).
- The showcase (prompt p26, published 05:30 IST): its headline now reads "Every value comes with a quote you can
  check."; its Source page shows all 163 files of the app as deployed, every one on the server-rendered /source/all,
  copied to groundex/explorer/lovable-src/ by scripts/lovable_source_all.py (no file holds a key-shaped string or any
  of our .env values).

## 20261212-wc-<redacted>: the first launch stopped (2026-12-12 05:59 IST; nothing measured)
- The training launched at 05:10 IST stopped at 05:18 IST, at about step 43 of 340, when the local Modal client that
  started it was ended (a time limit on the client, our mistake); with that client gone, Modal stopped the detached
  run. Nothing was sampled or scored. Its partial checkpoints were deleted and the same run (grpo-b3-mon-s2026, the
  same rows, recipe and training seed 2026) was started again from scratch at 05:59 IST; the rule and test are
  unchanged. The stopped run's log is kept (results/runs/20261212-wc-<redacted>/modal-train-b3-stopped.log).

## 2026-12-12 06:15 IST: the showcase's quote check reads Halo's GRPO completions files (p27)
- A judge suggested a tool for Halo users. Halo's GRPO trainers write <output_dir>/completions/completions_<step>.parquet
  (step, the chat-templated prompt, completion, one column per reward, advantage). The Quote check page now reads such
  files in the browser (several at once), finds groundex's prompt in each row, checks the completion with groundex's
  own quote check, and shows the acceptance rate by step (table and chart); a row without groundex's prompt is listed
  as not checkable. Published before 06:14 IST (the source copy of 06:14 holds it); its credits appear in the next usage reading.
- Example file (groundex/explorer/halo-completions-example.parquet, scripts/halo_completions_example.py): saved
  replies, not a training run: step 0 the base model's replies to the 20 specimen forms published as text, step 1
  groundex's, the prompts rendered with the released model's chat template, the reward column groundex's citation
  reward. On the live page it gives 122 answered fields, 81 accepted (66.4%) at step 0 and 128, 117 (91.4%) at step
  1, the same counts as groundex.quote_check.check run in Python on the same rows.
- The source copy (groundex/explorer/lovable-src/) refreshed from /source/all: 167 files (the reader, its chart and a
  test added); no key-shaped string and none of our .env values in any file.
