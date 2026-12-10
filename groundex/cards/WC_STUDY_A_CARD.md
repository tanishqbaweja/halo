---
license: apache-2.0
base_model: mistralai/Ministral-3-8B-Instruct-2512-BF16
tags:
- halo
- grpo
- white-circle
- document-extraction
---

# groundex White Circle study, arm A (seed 42): the reward hack, a research checkpoint, not the entry's model

This is the control arm of the White Circle study in the groundex entry to White Circle's Halo Competition: the same
recipe as [arm B3](https://huggingface.co/trebell/groundex-wc-study-b3) without White Circle. It is published to show
the reward hack that White Circle's policies prevent. The entry's model is
[trebell/ministral3-8b-groundex](https://huggingface.co/trebell/ministral3-8b-groundex).

**What it is.** Ministral 3 8B after two Halo stages: an earlier supervised fine-tuning checkpoint of groundex (SFT
v2) and then one epoch of offline GRPO with the label-free citation reward alone: a value earns credit when its quote
contains it.

**Training.** The same 340 groups and 5,432 replies as arm B3 (sampled from SFT v2 on hard generated training
documents, 16 per document); LoRA rank 32, alpha 64; `z_norm` advantages; the reinforce objective; KL 0.2; a
log-probability floor of -1.0; learning rate 2e-5; one epoch; seed 42; one H100 on Modal; merged.

**What it learned.** To fill fields the document does not state with verbatim quotes about something else, which the
citation reward pays for. Asked for a delivery address, it answers with the invoice address line. On the generated
eval (seed 1, 500 documents) the share of unstated fields answered rose from 1.47% at the start to 4.84%; on 4,000
fresh documents from 0.56% to 3.07%; on 22 real documents from 4.05% to 12.16% (valid replies). Document exact fell
from 0.932 to 0.874 on seed 1. Arm B3, with White Circle judging the contested answers, brought the same shares to
0.74%, 0.22% and 0%.

**Caveats.** A research checkpoint that shows a failure mode; do not use it for extraction. Every number here comes
from `groundex/results/white_circle_table.json` in the
[code repository](https://github.com/tanishqbaweja/halo/tree/work/groundex); the study's rows are in
[trebell/groundex-data](https://huggingface.co/datasets/trebell/groundex-data) (`study/`).
