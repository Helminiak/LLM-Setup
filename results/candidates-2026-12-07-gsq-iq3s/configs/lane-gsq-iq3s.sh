#!/usr/bin/env bash
# Candidate lane: ISTA-DASLab Qwen4-35B-A3B GSQ-RCO IQ3_S + BF16 n-gram table.
# Isolated on GPU1 / port 18999. GPU0 (18997) stays the production worker.
#
# Constraints from the owner directive:
#   - FP16 attention cache            -> --cache-type-k/v f16
#   - xhigh reasoning                 -> --reasoning-effort xhigh
#   - no artificial reasoning cap     -> no --reasoning-budget*, and requests omit
#                                        reasoning_budget_tokens
#   - all routed experts GPU-resident -> -ngl 999 (embedding + ngram stay in RAM by
#                                        design; llama.cpp pins them to CPU input layers)
# Usage: ./lane-gsq-iq3s.sh [ctx] [spec-args...]
#   ./lane-gsq-iq3s.sh 131072
#   ./lane-gsq-iq3s.sh 131072 --spec-type draft-mtp --spec-draft-n-max 2
set -uo pipefail
D=/home/joe/models/gsq-iq3
CTX="${1:-131072}"; shift || true
export CUDA_VISIBLE_DEVICES=1
BIN=/home/joe/.local/state/inference-research/qwen4-35b-a3b-20261204/build-sm120/bin/llama-server
exec "$BIN" \
  -m "$D/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf" \
  --ple "$D/ngram/Qwen4-35B-A3B-ngram-BF16.gguf" \
  --mmproj "$D/mmproj-Qwen4-35B-A3B-BF16.gguf" \
  --alias gsq-iq3s-candidate \
  --host 127.0.0.1 --port 18999 \
  -ngl 999 --device CUDA0 --split-mode none \
  --ctx-size "$CTX" --cache-type-k f16 --cache-type-v f16 --flash-attn on \
  --parallel 1 --batch-size 2048 --ubatch-size 512 \
  --load-mode mmap --lazy-mode on \
  --fit off --no-context-shift --jinja \
  --reasoning-effort xhigh --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 \
  --image-min-tokens 1024 \
  "$@"
