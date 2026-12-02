#!/usr/bin/env bash
# Experimental worker candidate. Live production configuration is not edited.
set -euo pipefail
[[ $# == 2 || $# == 3 || $# == 4 ]] || {
  echo "usage: $0 PORT CONTEXT (98304..262144) [ALIAS [VISION_PROJECTOR]]" >&2
  exit 2
}
port="$1"; context="$2"
alias="${3:-deepseek-v41-flash-tandem-long-context}"
[[ "$port" =~ ^[0-9]+$ && "$context" =~ ^[0-9]+$ ]] || exit 2
[[ "$alias" =~ ^[a-zA-Z0-9_.-]+$ ]] || exit 2
(( port >= 1024 && port <= 65535 && context >= 98304 && context <= 262144 )) || exit 2
ubatch=$(( (65536 * 512 / context) / 32 * 32 ))
(( ubatch < 32 )) && ubatch=32
(( ubatch > 512 )) && ubatch=512
engine=/home/joe/engines/tandem.cpp/v0.5.2-8d077f9fac33-sm120/llama-server
model=/home/joe/models/tandem/deepseek-v41-flash-iq2-xxs/DeepSeek-V4.1-Flash-1017-GSQ-RCO-IQ2_XXS-00001-of-00006.gguf
guard=/home/joe/.local/state/inference-research/p7-19-2026-11-11/dashboard/bin/lease_guard.sh
vision=()
if [[ $# == 4 ]]; then
  [[ -f "$4" && -r "$4" ]] || { echo "unreadable vision projector: $4" >&2; exit 2; }
  vision=(--mmproj "$4")
fi
export CUDA_VISIBLE_DEVICES=0,1 CUDA_DEVICE_ORDER=PCI_BUS_ID LLAMA_MOE_TAIL_SKIP=0
export LD_LIBRARY_PATH="$(dirname "$engine")${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$guard" "$engine" -m "$model" --alias "$alias" "${vision[@]}" \
  --n-gpu-layers 99 --device CUDA0,CUDA1 --split-mode layer --tensor-split 1,1 \
  -cmoe --moe-cache-mib 24576 --cache-ram 0 --ctx-size "$context" \
  --cache-type-k f16 --cache-type-v f16 --parallel 1 --flash-attn on \
  --batch-size 512 --ubatch-size "$ubatch" --fit off --spec-type none \
  --jinja --reasoning on --reasoning-effort 75 --no-context-shift --host 127.0.0.1 --port "$port" --no-webui
