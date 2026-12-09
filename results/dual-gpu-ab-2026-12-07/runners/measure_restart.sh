#!/usr/bin/env bash
# Measure GPU0 lane restart time: SATA model storage vs NVMe model storage.
# Same binary, same parameters; only the model paths differ.
set -uo pipefail

measure() {
  local unit="$1" label="$2"
  systemctl --user stop qwen4-lane-gpu0.service qwen4-lane-gpu0-nvme.service >/dev/null 2>&1
  sleep 3
  local t0 t1
  t0=$(date +%s%N)
  systemctl --user start "$unit"
  for _ in $(seq 1 600); do
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 1 http://127.0.0.1:18997/health 2>/dev/null)
    [ "$code" = "200" ] && break
    sleep 0.1
  done
  t1=$(date +%s%N)
  awk -v l="$label" -v a="$t0" -v b="$t1" 'BEGIN{printf "  %-6s %6.1f s\n", l, (b-a)/1e9}'
}

echo "=== restart timing (time to health=200) ==="
for round in 1 2 3; do
  echo "round $round:"
  measure qwen4-lane-gpu0.service      SATA
  measure qwen4-lane-gpu0-nvme.service NVMe
done
echo
echo "final state:"; systemctl --user is-active qwen4-lane-gpu0-nvme.service
curl -s --max-time 4 http://127.0.0.1:18997/props | python3 -c 'import json,sys;d=json.load(sys.stdin);print("  model_path:",d.get("model_path"))' 2>/dev/null
