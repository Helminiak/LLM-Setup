#!/usr/bin/env bash
# Download ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF IQ3_S + BF16 n-gram table + mmproj.
# Resumable (-C -). Verifies sha256 against the HF LFS oid afterwards.
set -uo pipefail
D=/home/joe/models/gsq-iq3
REPO=ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF
BASE="https://huggingface.co/${REPO}/resolve/main"
mkdir -p "$D/ngram"
cd "$D"

fetch() {  # $1 = remote path, $2 = local path
  local url="${BASE}/$1" out="$2"
  echo "=== $1"
  # retry loop: HF edge can drop large LFS transfers
  for attempt in 1 2 3 4 5; do
    curl -fL --retry 3 --retry-delay 5 --connect-timeout 30 \
         --speed-time 120 --speed-limit 10240 \
         -C - -o "$out" "$url" && { echo "OK $1"; return 0; }
    echo "attempt $attempt failed for $1, resuming..."
    sleep 10
  done
  echo "FAILED $1"; return 1
}

fetch "Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf" "Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf" || exit 1
fetch "ngram/Qwen4-35B-A3B-ngram-BF16.gguf" "ngram/Qwen4-35B-A3B-ngram-BF16.gguf" || exit 1
fetch "mmproj-Qwen4-35B-A3B-BF16.gguf" "mmproj-Qwen4-35B-A3B-BF16.gguf" || exit 1

echo "=== verify sha256 ==="
verify() {  # $1 local file, $2 expected sha256
  local got
  got=$(sha256sum "$1" | cut -d' ' -f1)
  if [ "$got" = "$2" ]; then echo "VERIFIED $1"; else
    echo "MISMATCH $1"; echo "  expected $2"; echo "  got      $got"; return 1; fi
}
RC=0
verify "Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf" "8f6eca998b30c253110c9916abcdc6d3ce659e771036feed1d918c92e92beb6e" || RC=1
verify "ngram/Qwen4-35B-A3B-ngram-BF16.gguf" "7acac59cc1bc60d702b85cb99bee81f9912a011b91e6051f836af5d45f70ad49" || RC=1
verify "mmproj-Qwen4-35B-A3B-BF16.gguf" "93d26db1c905ea7fe0635cd85ff7622c477b94dc5d6fbe3f9926a14ad123d69a" || RC=1
if [ "$RC" -ne 0 ]; then echo "INTEGRITY_FAILED"; exit 2; fi
echo "(full sha256 below for comparison)"
sha256sum Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf ngram/Qwen4-35B-A3B-ngram-BF16.gguf mmproj-Qwen4-35B-A3B-BF16.gguf
echo "=== sizes ==="
ls -l --block-size=G Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf ngram/Qwen4-35B-A3B-ngram-BF16.gguf mmproj-Qwen4-35B-A3B-BF16.gguf
echo "DOWNLOAD_COMPLETE"
