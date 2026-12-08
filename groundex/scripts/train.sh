#!/usr/bin/env bash
# Retrain the released model with the submitted recipe and merge the LoRA adapter into a standalone checkpoint, in one
# command: the manifest's run.command (the training run; finetune.eval_command scores the result).
#
#   bash groundex/scripts/train.sh [extra `halo launch` flags, e.g. --seed=7 or --max_steps=20]
#
# Run it from the repository root on one GPU, in the public Halo image (it calls `halo launch sft` and
# `halo run merge-peft-adapters`, nothing else). The recipe is groundex/configs/sft-ministral3-8b-lora-final.yaml
# (seed 42); it reads the training file trebell/groundex-data:sft@train from the Hugging Face Hub (public, no token).
# Outputs go outside the repository: $OUT/model (adapter checkpoints) and $OUT/merged (the merged model), with
# OUT=${OUT:-${TMPDIR:-/tmp}/groundex-train}. Score the merged model with
#   bash groundex/scripts/eval.sh --model "$OUT/merged" --seed 1 --n 500
set -euo pipefail

OUT=${OUT:-${TMPDIR:-/tmp}/groundex-train}
CONFIG=groundex/configs/sft-ministral3-8b-lora-final.yaml
[ -f "$CONFIG" ] || { echo "run this from the repository root ($CONFIG not found)" >&2; exit 1; }
if [ -e "$OUT/model" ] || [ -e "$OUT/merged" ]; then
  echo "$OUT already holds a run: remove $OUT/model and $OUT/merged, or set OUT to another folder" >&2
  exit 1
fi
mkdir -p "$OUT"

halo launch sft "$CONFIG" -n 1 --output_dir="$OUT/model" --report_to=none "$@"

# the trained adapter: the output folder itself, else its last checkpoint-<step> (Halo's last save)
if [ -f "$OUT/model/adapter_config.json" ]; then
  ADAPTER="$OUT/model"
else
  ADAPTER=$(for d in "$OUT"/model/checkpoint-*; do [ -d "$d" ] || continue; echo "${d##*checkpoint-} $d"; done | sort -n | tail -1 | cut -d' ' -f2-)
fi
[ -n "${ADAPTER:-}" ] && [ -f "$ADAPTER/adapter_config.json" ] || { echo "no saved adapter under $OUT/model" >&2; exit 1; }

halo run merge-peft-adapters --adapter_dir="$ADAPTER" --output_dir="$OUT/merged"
echo "merged model: $OUT/merged (from $ADAPTER)"
