#!/usr/bin/env bash
# Model B — Qwen4-35B-A3B GSQ-RCO IQ3_S + BF16 n-gram table (--ple) + BF16 mmproj
# MTP speculative decoding depth 2. Usage: lane-B.sh <CUDA_DEVICE> <PORT> [ctx] [extra args...]
set -uo pipefail
DEV="${1:?device}"; PORT="${2:?port}"; CTX="${3:-262144}"; shift 3
export CUDA_VISIBLE_DEVICES="$DEV"
exec /home/joe/.local/state/inference-research/qwen4-35b-a3b-20261204/build-sm120/bin/llama-server \
  -m /home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf \
  --ple /home/joe/models/gsq-iq3/ngram/Qwen4-35B-A3B-ngram-BF16.gguf \
  --mmproj /home/joe/models/gsq-iq3/mmproj-Qwen4-35B-A3B-BF16.gguf \
  --alias gsq-iq3s-gpu"$DEV"-qualification \
  --host 127.0.0.1 --port "$PORT" \
  -ngl 999 --device CUDA0 --split-mode none --ctx-size "$CTX" \
  --cache-type-k f16 --cache-type-v f16 --flash-attn on --parallel 1 \
  --batch-size 2048 --ubatch-size 512 --load-mode mmap --lazy-mode on \
  --fit off --no-context-shift --jinja \
  --reasoning-effort xhigh --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 \
  --image-min-tokens 1024 --spec-type draft-mtp --spec-draft-n-max 2 "$@"
