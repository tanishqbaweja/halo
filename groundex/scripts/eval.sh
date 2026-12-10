#!/usr/bin/env bash
# Score a model on grounded extraction with one command (base model and fine-tune alike):
#
#   bash scripts/eval.sh --model <hub id or local path> --seed <n> [--n 500] [--gen-seed <n>] [--data items.jsonl]
#
# If VLLM_SERVER_URL is set (e.g. http://host:8000/v1) the model must already be served there under the name in
# SERVED_MODEL_NAME (default "model"), started with the flags this script uses itself: `vllm serve <model>
# --served-model-name model --max-model-len 16384 --config-format hf --load-format hf --tokenizer-mode hf` (the
# tool-call flags below do not affect these requests); --model still names the
# model for the output folder and the reply cache. Otherwise this script starts vLLM itself on this machine (the
# Halo 1.3.0 vLLM image has it) with the settings every reported number used, and stops it at the end. Prints the metrics as JSON; replies,
# per-item scores and metrics are written under --out (default: ${TMPDIR:-/tmp}/groundex-eval/<model>-seed<seed>,
# outside the repository tree). The eval items come from the generator (--n items of the eval split) or from --data.
# --seed also picks the generator seed unless --gen-seed is given: decoding is greedy, so the seed's job is to choose
# the items. Seeds 1, 2 and 3 are the three reported runs; any other seed gives fresh items.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1  # no __pycache__ inside the repository tree either

MODEL="" SEED=0 N=500 GEN_SEED="" DATA="" OUT="" PORT="${PORT:-8123}"
while [ $# -gt 0 ]; do
  case "$1" in
    --model) MODEL=$2; shift ;;
    --seed) SEED=$2; shift ;;
    --n) N=$2; shift ;;
    --gen-seed) GEN_SEED=$2; shift ;;
    --data) DATA=$2; shift ;;
    --out) OUT=$2; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done
[ -n "$MODEL" ] || { echo "--model is required" >&2; exit 2; }
GEN_SEED=${GEN_SEED:-$SEED}
HERE=$(cd "$(dirname "$0")/.." && pwd)
OUT=${OUT:-${TMPDIR:-/tmp}/groundex-eval/$(echo "$MODEL" | tr '/:' '__')-seed$SEED}
mkdir -p "$OUT"

SERVER_PID=""
cleanup() { [ -n "$SERVER_PID" ] && kill "$SERVER_PID" 2>/dev/null || true; }
trap cleanup EXIT

# python3 where the image has no `python` (the health check below uses it too, so curl is not needed)
PY=$(command -v python3 || command -v python)

if [ -z "${VLLM_SERVER_URL:-}" ]; then
  vllm serve "$MODEL" --served-model-name model --max-model-len 16384 \
    --config-format hf --load-format hf --tokenizer-mode hf \
    --enable-auto-tool-choice --tool-call-parser mistral \
    --gpu-memory-utilization 0.90 --port "$PORT" > "$OUT/vllm.log" 2>&1 &
  SERVER_PID=$!
  URL="http://127.0.0.1:$PORT/v1"
  HEALTHY=0
  for _ in $(seq 1 300); do
    if "$PY" -c "import sys, urllib.request; urllib.request.urlopen(sys.argv[1], timeout=5)" \
        "http://127.0.0.1:$PORT/health" > /dev/null 2>&1; then HEALTHY=1; break; fi
    kill -0 "$SERVER_PID" 2>/dev/null || { echo "vLLM exited; see $OUT/vllm.log" >&2; exit 1; }
    sleep 5
  done
  [ "$HEALTHY" = 1 ] || { echo "vLLM did not become healthy in 25 minutes; see $OUT/vllm.log" >&2; exit 1; }
  SERVED=model
else
  URL=$VLLM_SERVER_URL
  SERVED=${SERVED_MODEL_NAME:-model}
fi

ARGS=(--model "$SERVED" --model-id "$MODEL" --seed "$SEED" --base-url "$URL" --temperature 0 --max-tokens 2048 --workers 32 --out "$OUT")
if [ -n "$DATA" ]; then ARGS+=(--data "$DATA"); else ARGS+=(--gen-seed "$GEN_SEED" --n "$N"); fi
PYTHONPATH="$HERE${PYTHONPATH:+:$PYTHONPATH}" "$PY" -m groundex.run_eval "${ARGS[@]}"
