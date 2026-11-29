#!/usr/bin/env bash
set -euo pipefail

readonly CONFIG=/home/joe/.config/llama-swap/config.yaml
readonly BACKUP=/home/joe/.config/llama-swap/config.yaml.bak-tandem-20261129T151700Z
readonly LLAMA_SWAP=/home/joe/.local/bin/llama-swap
readonly MODEL=deepseek-v41-flash-tandem
readonly EXPECTED_CURRENT=62e091c9641fafc130ce34b45c5d8759060e7bb465bfd9b98b0adfef116416f8
readonly EXPECTED_BACKUP=3e88f208ac6367d9cdf97efae0d162a8d5ab622ea7fe7b2f5e343b6cea0e2199

if [[ ${1:-} != --apply ]]; then
  echo "usage: $0 --apply" >&2
  echo "restores $BACKUP after unloading $MODEL; model and engine files are retained" >&2
  exit 64
fi

[[ -f "$CONFIG" && -f "$BACKUP" ]] || { echo "config or backup missing" >&2; exit 65; }
[[ $(sha256sum "$CONFIG" | awk '{print $1}') == "$EXPECTED_CURRENT" ]] || {
  echo "live config changed; refuse to overwrite unrelated changes" >&2; exit 66;
}
[[ $(sha256sum "$BACKUP" | awk '{print $1}') == "$EXPECTED_BACKUP" ]] || {
  echo "rollback backup identity mismatch" >&2; exit 67;
}
"$LLAMA_SWAP" -config "$BACKUP" -validate

curl --fail --silent --show-error -X POST \
  "http://127.0.0.1:8080/api/models/unload/$MODEL" \
  -H 'Content-Type: application/json' -d '{}' >/dev/null

[[ $(sha256sum "$CONFIG" | awk '{print $1}') == "$EXPECTED_CURRENT" ]] || {
  echo "live config changed during unload; abort" >&2; exit 68;
}

snapshot="${CONFIG}.pre-rollback-$(date -u +%Y%m%dT%H%M%SZ)"
cp -a -- "$CONFIG" "$snapshot"
cp -a -- "$BACKUP" "$CONFIG"
"$LLAMA_SWAP" -config "$CONFIG" -validate
echo "rollback applied; previous tandem config retained at $snapshot"
