#!/usr/bin/env bash
# Launch BASE-GSQ-001 (Qwen4-35B-A3B GSQ-RCO IQ3_S, 262144 ctx, FP16 KV, MTP depth 2).
#
# Usage: launch.sh [gpu_index] [port] [ctx]
#   launch.sh             -> GPU1, :18999, 262144  (the qualified baseline locus)
#   BASE_GSQ_ALIAS=base-gsq-001-gpu0 launch.sh 0 18997
#                          -> GPU0 with the same artifacts and settings, for matched
#                            control runs after the dual-GSQ memory/PCIe smoke test
#
# Always launch through systemd-run with an explicit host-memory budget. A 4 GiB cgroup
# silently OOM-kills this lane (see README).
set -euo pipefail

GPU="${1:-1}"
PORT="${2:-18999}"
CTX="${3:-262144}"
BUDGET="${BASE_GSQ_MEMORY_MAX:-16G}"

D=/home/joe/models/gsq-iq3
BIN=/home/joe/.local/state/inference-research/qwen4-35b-a3b-20261204/build-sm120/bin/llama-server
UNIT="base-gsq-001-gpu${GPU}-${PORT}"
# Alias must match the consuming worker profile default_model, or requests fail.
ALIAS="${BASE_GSQ_ALIAS:-gsq-iq3s-candidate}"

if [ ! -x "$BIN" ]; then echo "missing engine binary: $BIN" >&2; exit 1; fi
for f in "$D/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf" \
         "$D/ngram/Qwen4-35B-A3B-ngram-BF16.gguf" \
         "$D/mmproj-Qwen4-35B-A3B-BF16.gguf"; do
  [ -f "$f" ] || { echo "missing artifact: $f" >&2; exit 1; }
done

exec systemd-run --user --unit="$UNIT" \
  -p MemoryMax="$BUDGET" -p MemorySwapMax="$BUDGET" \
  -E CUDA_VISIBLE_DEVICES="$GPU" \
  "$BIN" \
    -m "$D/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf" \
    --ple "$D/ngram/Qwen4-35B-A3B-ngram-BF16.gguf" \
    --mmproj "$D/mmproj-Qwen4-35B-A3B-BF16.gguf" \
    --alias "$ALIAS" \
    --host 127.0.0.1 --port "$PORT" \
    -ngl 999 --device CUDA0 --split-mode none \
    --ctx-size "$CTX" --cache-type-k f16 --cache-type-v f16 --flash-attn on \
    --parallel 1 --batch-size 2048 --ubatch-size 512 \
    --load-mode mmap --lazy-mode on \
    --fit off --no-context-shift --jinja \
    --reasoning-effort xhigh \
    --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 \
    --repeat-penalty 1.0 --repeat-last-n 64 \
    --image-min-tokens 1024 \
    --spec-type draft-mtp --spec-draft-n-max 2
