#!/usr/bin/env bash
# Deterministic verification of BASE-GSQ-001 against manifest.json.
# Usage: verify.sh [port] [--rehash]
#   verify.sh              -> structural + live checks on :18999
#   verify.sh 18997        -> same checks against another lane port
#   verify.sh 18999 --rehash -> also re-hash the 57 GB of model artifacts
#
# --rehash is deliberately opt-in: a full read of foundation+engram perturbs NVMe and
# page-cache behaviour, so it must not run during a frozen latency/disk-read measurement.
set -uo pipefail

PORT="${1:-18999}"
[ "${PORT}" = "--rehash" ] && { PORT=18999; REHASH=1; }
REHASH="${REHASH:-0}"
[ "${2:-}" = "--rehash" ] && REHASH=1

D=/home/joe/models/gsq-iq3
BIN=/home/joe/.local/state/inference-research/qwen4-35b-a3b-20261204/build-sm120/bin/llama-server
LLAMA=/home/joe/.local/state/inference-research/qwen4-35b-a3b-20261204/llama.cpp
fail=0
say() { printf '%-34s %s\n' "$1" "$2"; }
chk() { if [ "$2" = "$3" ]; then say "$1" "OK  $3"; else say "$1" "FAIL expected $3 got $2"; fail=1; fi; }

echo "== artifacts =="
for pair in \
  "foundation|$D/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf|16613949728|8f6eca998b30c253110c9916abcdc6d3ce659e771036feed1d918c92e92beb6e" \
  "engram_bf16|$D/ngram/Qwen4-35B-A3B-ngram-BF16.gguf|40960917696|7acac59cc1bc60d702b85cb99bee81f9912a011b91e6051f836af5d45f70ad49" \
  "mmproj|$D/mmproj-Qwen4-35B-A3B-BF16.gguf|902822048|93d26db1c905ea7fe0635cd85ff7622c477b94dc5d6fbe3f9926a14ad123d69a" ; do
  IFS='|' read -r name path bytes sha <<<"$pair"
  [ -f "$path" ] || { say "$name.size" "FAIL missing $path"; fail=1; continue; }
  chk "$name.size" "$(stat -c %s "$path")" "$bytes"
  if [ "$REHASH" = "1" ]; then
    got=$(sha256sum "$path" | cut -d' ' -f1)
    chk "$name.sha256" "$got" "$sha"
  else
    say "$name.sha256" "SKIP (use --rehash; recorded $sha)"
  fi
done

echo "== engine =="
chk "binary.sha256" "$(sha256sum "$BIN" | cut -d' ' -f1)" \
  "3c95726a12706a756a2729e90f311b486b0fcfcd6f0883860c34e5157b98c5e4"
chk "llama.cpp.commit" "$(git -C "$LLAMA" rev-parse HEAD 2>/dev/null)" \
  "72a780e6a6b5e64aee96379f67765760003d7948"

echo "== live lane :$PORT =="
props=$(curl -s --max-time 8 "http://127.0.0.1:$PORT/props" 2>/dev/null)
if [ -z "$props" ]; then
  say "health" "FAIL no /props on :$PORT"; fail=1
else
  eval "$(printf '%s' "$props" | python3 -c '
import json,sys
d=json.load(sys.stdin); g=d.get("default_generation_settings") or {}; p=g.get("params") or g
def gv(k,dflt=""):
    v=p.get(k,dflt); return v
print("MODEL=%r" % d.get("model_path",""))
print("NCTX=%r" % g.get("n_ctx",0))
print("TEMP=%r" % round(float(gv("temperature",0)),3))
print("TOPP=%r" % round(float(gv("top_p",0)),3))
print("TOPK=%r" % gv("top_k",0))
print("MINP=%r" % round(float(gv("min_p",0)),3))
print("PRES=%r" % round(float(gv("presence_penalty",0)),3))
print("REPEAT=%r" % round(float(gv("repeat_penalty",0)),3))
')"
  chk "props.model" "$MODEL" "$D/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf"
  chk "props.n_ctx" "$NCTX" "262144"
  chk "props.temperature" "$TEMP" "1.0"
  chk "props.top_p" "$TOPP" "0.95"
  chk "props.top_k" "$TOPK" "20"
  chk "props.min_p" "$MINP" "0.0"
  chk "props.presence_penalty" "$PRES" "0.0"
  chk "props.repeat_penalty" "$REPEAT" "1.0"
fi

echo "== host =="
say "swap_used_gb" "$(awk '/^SwapTotal:/{t=$2}/^SwapFree:/{f=$2}END{printf "%.1f", (t-f)/1048576}' /proc/meminfo)"
say "mem_pressure_full_avg10" "$(awk '/^full/{sub(/.*avg10=/,"");sub(/ .*/,"");print}' /proc/pressure/memory)"

if [ "$fail" = "0" ]; then echo "RESULT: PASS"; else echo "RESULT: FAIL"; fi
exit "$fail"
