#!/usr/bin/env bash
# Launch BASE-GSQ-001 (Qwen4-35B-A3B GSQ-RCO IQ3_S, 262144 ctx, FP16 KV, MTP depth 2).
#
# Usage: launch.sh GPU PORT [ctx]          (GPU and PORT are required; there is no default lane)
#   launch.sh 1 18999                       -> GPU1, the qualified baseline locus
#   BASE_GSQ_ALIAS=base-gsq-001-gpu0 launch.sh 0 18997
#                                           -> GPU0 with the same artifacts and settings, for
#                                              matched control runs
#
# Refuses, before anything is created, unless ALL of these hold:
#   - PORT has no listener on any address (fail-closed if ownership cannot be determined)
#   - the qualification lease is absent
#   - the handover guard (`handover-guard.sh check`) authorises lane mutation
#   - no unit of the chosen name already exists
#
# The unit name is the one the handover guard binds to (tools/lane_gate.sh GATE_GSQ_UNIT):
# `gsq-iq3s-262144` on :18999, `gsq-iq3s-262144-p<PORT>` elsewhere, so the guard's cgroup
# test recognises either as a qualification-class lane.
#
# Always launch through systemd-run with an explicit host-memory budget. A 4 GiB cgroup
# silently OOM-kills this lane (see README).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GATE_HERE="$HERE"
# shellcheck source=tools/lane_gate.sh
. "$HERE/tools/lane_gate.sh"

refuse() { echo "REFUSING: $*" >&2; exit 2; }

[ $# -ge 2 ] || refuse "usage: launch.sh GPU PORT [ctx] — GPU and PORT must be explicit"
GPU="$1"
PORT="$2"
CTX="${3:-262144}"
BUDGET="${BASE_GSQ_MEMORY_MAX:-16G}"
case "$GPU" in 0|1) ;; *) refuse "GPU must be 0 or 1, got '$GPU'";; esac
case "$PORT" in ''|*[!0-9]*) refuse "PORT must be numeric, got '$PORT'";; esac

D=/home/joe/models/gsq-iq3
BIN=/home/joe/.local/state/inference-research/qwen4-35b-a3b-20261204/build-sm120/bin/llama-server
if [ "$PORT" = 18999 ]; then UNIT="$GATE_GSQ_UNIT"; else UNIT="$GATE_GSQ_UNIT-p$PORT"; fi
# Alias must match the consuming worker profile default_model, or requests fail.
ALIAS="${BASE_GSQ_ALIAS:-gsq-iq3s-candidate}"

if [ ! -x "$BIN" ]; then echo "missing engine binary: $BIN" >&2; exit 1; fi
for f in "$D/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf" \
         "$D/ngram/Qwen4-35B-A3B-ngram-BF16.gguf" \
         "$D/mmproj-Qwen4-35B-A3B-BF16.gguf"; do
  [ -f "$f" ] || { echo "missing artifact: $f" >&2; exit 1; }
done

if owners=$(port_owners "$PORT"); then :; else
  refuse "ownership of :$PORT cannot be determined (rc $?); treating it as busy"
fi
[ -z "$owners" ] || refuse ":$PORT is busy (pid $(echo $owners))"
lease_held && refuse "qualification lease present at $GATE_LEASE"
guard_check || refuse "handover guard did not authorise lane mutation"
load=$(systemctl --user show "$UNIT.service" -p LoadState --value 2>/dev/null) || load=""
[ "$load" = "not-found" ] || refuse "unit $UNIT.service already exists (LoadState '${load:-unknown}')"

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
