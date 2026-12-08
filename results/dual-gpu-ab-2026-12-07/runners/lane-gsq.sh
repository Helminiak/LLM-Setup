#!/usr/bin/env bash
# Parameterized GSQ-RCO lane. One script for every quantization so that an A/B between two
# quants differs in exactly one variable: the model file (and the alias that names it).
#
# Everything else is held fixed by construction: runtime binary, n-gram table, mmproj,
# f16 KV cache, xhigh reasoning, sampling, batch sizes, mmap/lazy loading, MTP state.
#
# Usage:
#   MODEL=/path/to/model.gguf ALIAS=name PORT=18999 GPU=1 ./lane-gsq.sh [ctx] [spec-args...]
#
#   # IQ3_S, 262144 ctx, MTP depth 2
#   MODEL=/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf \
#     ALIAS=gsq-iq3s-candidate PORT=18999 GPU=1 \
#     ./lane-gsq.sh 262144 --spec-type draft-mtp --spec-draft-n-max 2
#
# Shared artifacts (never duplicated per quant — one verified copy):
#   NGRAM  BF16 n-gram table, sha256 7acac59c…  (40,960,917,696 bytes)
#   MMPROJ BF16 mmproj,       sha256 93d26db1…  (   902,822,048 bytes)
#
# Constraints carried over from the owner directive:
#   - FP16 attention cache            -> --cache-type-k/v f16
#   - xhigh reasoning                 -> --reasoning-effort xhigh
#   - no artificial reasoning cap     -> no --reasoning-budget*; requests omit reasoning_budget_tokens
#   - all routed experts GPU-resident -> -ngl 999
#   - never load or evict a model to free an occupied lane; stop the previous lane explicitly.
set -uo pipefail

: "${MODEL:?MODEL is required}"
: "${ALIAS:?ALIAS is required}"
: "${PORT:=18999}"
: "${GPU:=1}"
: "${NGRAM:=/home/joe/models/gsq-iq3/ngram/Qwen4-35B-A3B-ngram-BF16.gguf}"
: "${MMPROJ:=/home/joe/models/gsq-iq3/mmproj-Qwen4-35B-A3B-BF16.gguf}"
: "${BIN:=/home/joe/.local/state/inference-research/qwen4-35b-a3b-20261204/build-sm120/bin/llama-server}"

CTX="${1:-131072}"; shift || true
export CUDA_VISIBLE_DEVICES="$GPU"

exec "$BIN" \
  -m "$MODEL" \
  --ple "$NGRAM" \
  --mmproj "$MMPROJ" \
  --alias "$ALIAS" \
  --host 127.0.0.1 --port "$PORT" \
  -ngl 999 --device CUDA0 --split-mode none \
  --ctx-size "$CTX" --cache-type-k f16 --cache-type-v f16 --flash-attn on \
  --parallel 1 --batch-size 2048 --ubatch-size 512 \
  --load-mode mmap --lazy-mode on \
  --fit off --no-context-shift --jinja \
  --reasoning-effort xhigh --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 \
  --image-min-tokens 1024 \
  "$@"
