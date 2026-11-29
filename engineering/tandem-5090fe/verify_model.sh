#!/usr/bin/env bash
set -uo pipefail

readonly MODEL_DIR=/home/joe/models/tandem/deepseek-v41-flash-iq2-xxs
readonly MANIFEST=/home/joe/tandem-commissioning/engineering/tandem-5090fe/model-manifest.sha256
status=0

cd "$MODEL_DIR" || exit 2
while read -r expected filename; do
  [[ -n "$expected" && -n "$filename" ]] || continue
  actual=$(sha256sum -- "$filename" | awk '{print $1}') || exit 3
  result=PASS
  if [[ "$actual" != "$expected" ]]; then
    result=FAIL
    status=1
  fi
  printf '%s  actual=%s expected=%s file=%s\n' "$result" "$actual" "$expected" "$filename"
done < "$MANIFEST"

exit "$status"
