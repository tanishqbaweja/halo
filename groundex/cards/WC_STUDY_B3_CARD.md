---
license: apache-2.0
base_model: mistralai/Ministral-3-8B-Instruct-2512-BF16
tags:
- halo
- grpo
- white-circle
- document-extraction
---

# groundex White Circle study, arm B3 (seed 42): a research checkpoint, not the entry's model

This is one arm of the White Circle study in the groundex entry to White Circle's Halo Competition. The entry's model
is [trebell/ministral3-8b-groundex](https://huggingface.co/trebell/ministral3-8b-groundex); this checkpoint is
published so the study's White Circle-trained model can be run and inspected.

**What it is.** Ministral 3 8B after two Halo stages: an earlier supervised fine-tuning checkpoint of groundex (SFT
v2, the released model's predecessor) and then one epoch of offline GRPO in which White Circle scored the sampled
replies.

**The reward (arm B3).** The label-free citation reward (a value earns credit when its quote contains it) minus 1.0
whenever White Circle flags a contested answer: an answer to a field that another sampled reply to the same document
leaves null. One White Circle term carries four grounding policies (value support, field match, unstated field,
missed field), created with Halo's `create-whitecircle-policies`.

**Training.** 340 groups, 5,432 replies sampled from SFT v2 on hard generated training documents (16 per document);
LoRA rank 32, alpha 64; `z_norm` advantages; the reinforce objective; KL 0.2; a log-probability floor of -1.0;
learning rate 2e-5; one epoch; seed 42; one H100 on Modal; merged.

**Results** (greedy decoding, the evaluation's settings; unstated fields answered counted on valid replies):

| Model | Generated eval, seed 1 (500): document exact / unstated answered / stated left empty | 4,000 fresh documents: document exact / unstated answered | 22 real documents: document exact / unstated answered |
|---|---|---|---|
| Start (SFT v2) | 0.932 / 1.47% / 1 | 0.9705 / 0.56% | 0.3182 / 4.05% |
| Arm A, citation reward only ([trebell/groundex-wc-study-a](https://huggingface.co/trebell/groundex-wc-study-a)) | 0.874 / 4.84% / 1 | 0.9125 / 3.07% | 0.3182 / 12.16% |
| **Arm B3, this model** | 0.9 / 0.74% / 24 | 0.9715 / 0.22% | 0.3636 / 0% (21 of 22 replies valid) |

Without White Circle the citation reward teaches the model to fill fields the document does not state with verbatim
quotes about something else (arm A); with White Circle judging the contested answers, fills fall below the start.

**Caveats.** The penalty is fragile: two of B3's three runs (seed 7, and a later seed-42 retrain for the training
monitor) ended with broken replies; this is the run that stayed valid. B3 leaves more stated fields empty (24 against
1 on seed 1). A code-only penalty on every contested answer suppresses fills further but penalises far more honest
answers. Every number here comes from `groundex/results/white_circle_table.json` in the
[code repository](https://github.com/tanishqbaweja/halo/tree/work/groundex); the study's rows and White Circle verdicts
are in [trebell/groundex-data](https://huggingface.co/datasets/trebell/groundex-data) (`study/`).

**Use.** The same prompt and reply format as groundex (`groundex/groundex/prompt.py`): a document and a field list in,
one JSON object out, each value with a verbatim quote or null.
