#!/usr/bin/env bash
# Model A — Qwen4-35B-A3B UD-IQ4_XS + shared UD-Q8_K_XL Engram (--ple) + F16 mmproj
# No MTP, no LoRA, no recurrence. Frozen production-candidate configuration.
# Usage: lane-A.sh <CUDA_DEVICE> <PORT> [extra llama-server args...]
set -uo pipefail
DEV="${1:?device}"; PORT="${2:?port}"; shift 2
export CUDA_VISIBLE_DEVICES="$DEV"
exec /home/joe/.local/state/inference-research/qwen4-35b-a3b-20261204/build-sm120/bin/llama-server \
  -m /mnt/llm/model-candidates/qwen4-35b-a3b-ud-iq4-xs/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf \
  --ple /mnt/llm/model-candidates/qwen4-35b-a3b-ud-q8-k-xl/Qwen4-35B-A3B-UD-Q8_K_XL-00002-of-00002.gguf \
  --mmproj /mnt/llm/model-candidates/qwen4-35b-a3b-ud-q8-k-xl/mmproj-F16.gguf \
  --alias qwen4-iq4xs-q8engram-gpu"$DEV"-qualification \
  --host 127.0.0.1 --port "$PORT" \
  -ngl 999 --device CUDA0 --split-mode none --ctx-size 131072 \
  --cache-type-k f16 --cache-type-v f16 --flash-attn on --parallel 1 \
  --batch-size 2048 --ubatch-size 512 --load-mode mmap --lazy-mode on \
  -ot per_layer_token_embd=CPU --fit off --no-context-shift --jinja \
  --reasoning-effort high --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 \
  --image-min-tokens 1024 "$@"
