#!/usr/bin/env bash
# After a fresh restart, measure prefill + TTFT on cold pages: SATA vs NVMe model storage.
set -uo pipefail

probe() {
  local label="$1"
  # 8000 words of padding forces real prefill work and cold page faults into the model file
  python3 - "$label" <<'PY'
import json, sys, time, urllib.request
label = sys.argv[1]
pad = "the quick brown fox jumps over the lazy dog " * 180
payload = {"model": "qwen4-iq4xs-q8engram-gpu0-qualification",
           "messages": [{"role": "user", "content": pad + "\nReply with the single word OK."}],
           "max_tokens": 8, "temperature": 0.0, "stream": False}
req = urllib.request.Request("http://127.0.0.1:18997/v1/chat/completions",
                             data=json.dumps(payload).encode(),
                             headers={"Content-Type": "application/json"})
t0 = time.time()
with urllib.request.urlopen(req, timeout=600) as r:
    d = json.load(r)
wall = time.time() - t0
u = d.get("usage") or {}
print(f"  {label:6} wall={wall:6.2f}s prompt_tokens={u.get('prompt_tokens')} "
      f"completion={u.get('completion_tokens')}")
PY
}

for round in 1 2; do
  echo "round $round:"
  for pair in "qwen4-lane-gpu0.service:SATA" "qwen4-lane-gpu0-nvme.service:NVMe"; do
    unit="${pair%%:*}"; label="${pair#*:}"
    systemctl --user stop qwen4-lane-gpu0.service qwen4-lane-gpu0-nvme.service >/dev/null 2>&1
    sleep 3
    systemctl --user start "$unit"
    for _ in $(seq 1 600); do
      code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 1 http://127.0.0.1:18997/health 2>/dev/null)
      [ "$code" = "200" ] && break
      sleep 0.1
    done
    probe "$label"
  done
done
systemctl --user stop qwen4-lane-gpu0.service >/dev/null 2>&1
systemctl --user start qwen4-lane-gpu0-nvme.service
echo "restored to NVMe lane"
