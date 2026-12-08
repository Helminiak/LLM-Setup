#!/usr/bin/env bash
# MTP depth matrix: measure the SAME prompts at MTP off / depth 2 / depth 3.
# Each config gets a clean process so KV cache and draft context state are not shared.
set -uo pipefail
D=/home/joe/models/gsq-iq3
PORT=18999

stop_lane() {
  local p
  p=$(ss -ltnp 2>/dev/null | grep ":${PORT} " | grep -oP 'pid=\K[0-9]+' | head -1)
  [ -n "${p:-}" ] && { kill -TERM "$p" 2>/dev/null; }
  for _ in $(seq 1 60); do ss -ltn 2>/dev/null | grep -q ":${PORT} " || return 0; sleep 1; done
  return 0
}

wait_health() {
  for i in $(seq 1 180); do
    c=$(curl -s -m 5 -o /dev/null -w "%{http_code}" "http://127.0.0.1:${PORT}/health" 2>/dev/null)
    if [ "$c" = "200" ]; then echo "  healthy ~$((i*5))s"; return 0; fi
    sleep 5
  done
  echo "  FAILED to become healthy"; return 1
}

start_lane() {  # $1 = log suffix, rest = extra args
  local tag="$1"; shift
  ( cd "$D" && setsid ./lane-gsq-iq3s.sh 131072 "$@" > "mtp-${tag}.log" 2>&1 < /dev/null & )
  wait_health
}

for spec in "off|" "d2|--spec-type draft-mtp --spec-draft-n-max 2" "d3|--spec-type draft-mtp --spec-draft-n-max 3"; do
  tag="${spec%%|*}"; args="${spec#*|}"
  echo "=== config: $tag (args: ${args:-none}) ==="
  stop_lane
  # shellcheck disable=SC2086
  start_lane "$tag" $args || { echo "skipping $tag"; continue; }
  echo "--- MTP evidence ---"
  grep -icE "creating MTP draft context" "$D/mtp-${tag}.log" 2>/dev/null || true
  echo "--- bench ---"
  /usr/bin/python3 "$D/mtp_bench.py" "$tag"
done

echo "MATRIX_DONE"
