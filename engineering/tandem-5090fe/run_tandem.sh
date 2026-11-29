#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 2 || $# -gt 5 ]]; then
  echo "usage: $0 PORT CONTEXT [TENSOR_SPLIT] [dual|gpu0] [CACHE_MARGIN_MIB]" >&2
  exit 2
fi

readonly PORT="$1"
readonly CONTEXT="$2"
readonly TENSOR_SPLIT="${3:-1,1}"
readonly GPU_MODE="${4:-dual}"
readonly CACHE_MARGIN_MIB="${5:-512}"
readonly ENGINE="/home/joe/engines/tandem.cpp/v0.5.2-8d077f9fac33-sm120/llama-server"
readonly MODEL_DIR="/home/joe/models/tandem/deepseek-v41-flash-iq2-xxs"
readonly MODEL="$MODEL_DIR/DeepSeek-V4.1-Flash-1017-GSQ-RCO-IQ2_XXS-00001-of-00006.gguf"
readonly LEASE_GUARD="/home/joe/.local/state/inference-research/p7-19-2026-11-11/dashboard/bin/lease_guard.sh"
readonly STATE_DIR="/home/joe/.local/state/tandem-5090fe"

if ! [[ "$PORT" =~ ^[0-9]+$ ]] || (( PORT < 1024 || PORT > 65535 )); then
  echo "invalid port: $PORT" >&2
  exit 2
fi
if ! [[ "$CONTEXT" =~ ^[0-9]+$ ]] || (( CONTEXT < 8192 || CONTEXT > 262144 )); then
  echo "invalid context: $CONTEXT" >&2
  exit 2
fi
[[ "$TENSOR_SPLIT" =~ ^[0-9]+([.][0-9]+)?,[0-9]+([.][0-9]+)?$ ]] || {
  echo "invalid tensor split: $TENSOR_SPLIT" >&2
  exit 2
}
[[ "$GPU_MODE" == dual || "$GPU_MODE" == gpu0 ]] || {
  echo "invalid GPU mode: $GPU_MODE" >&2
  exit 2
}
if ! [[ "$CACHE_MARGIN_MIB" =~ ^[0-9]+$ ]] || (( CACHE_MARGIN_MIB < 256 || CACHE_MARGIN_MIB > 16384 )); then
  echo "invalid cache margin MiB: $CACHE_MARGIN_MIB" >&2
  exit 2
fi

mkdir -p "$STATE_DIR"

export CUDA_DEVICE_ORDER=PCI_BUS_ID
if [[ "$GPU_MODE" == dual ]]; then
  export CUDA_VISIBLE_DEVICES=0,1
  readonly -a DEVICE_ARGS=(--device "CUDA0,CUDA1" --split-mode layer --tensor-split "$TENSOR_SPLIT")
else
  export CUDA_VISIBLE_DEVICES=0
  readonly -a DEVICE_ARGS=(--device CUDA0 --split-mode layer)
fi
LD_LIBRARY_PATH="$(dirname "$ENGINE")${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export LD_LIBRARY_PATH
export LLAMA_MOE_TAIL_SKIP=0
export LLAMA_MOE_SHARE_TUNE=1
export LLAMA_MOE_TUNE_FILE="$STATE_DIR/share-tune.tsv"
export LLAMA_MOE_HOT_SAVE="$STATE_DIR/hot-experts.txt"
if [[ -s "$STATE_DIR/hot-experts.txt" ]]; then
  export LLAMA_MOE_HOT_LIST="$STATE_DIR/hot-experts.txt"
fi

exec "$LEASE_GUARD" "$ENGINE" \
  -m "$MODEL" \
  --alias deepseek-v41-flash-tandem \
  --n-gpu-layers 99 \
  "${DEVICE_ARGS[@]}" \
  -cmoe \
  --moe-cache-mib auto \
  --moe-cache-margin-mib "$CACHE_MARGIN_MIB" \
  --cache-ram 0 \
  --ctx-size "$CONTEXT" \
  --cache-type-k f16 \
  --cache-type-v f16 \
  --parallel 1 \
  --flash-attn on \
  --jinja \
  --reasoning on \
  --reasoning-effort 75 \
  --host 127.0.0.1 \
  --port "$PORT" \
  --no-webui
