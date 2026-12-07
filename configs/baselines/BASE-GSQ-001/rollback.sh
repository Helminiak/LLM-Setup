#!/usr/bin/env bash
# Restore the IQ4_XS reference lane on GPU0 (:18997). Companion to BASE-GSQ-001.
# The unit file is version-controlled at ~/.config/systemd/user/qwen4-lane-gpu0-nvme.service,
# so rollback is a unit start, not a rebuild.
set -euo pipefail
UNIT=qwen4-lane-gpu0-nvme.service

systemctl --user daemon-reload
systemctl --user enable --now "$UNIT"
sleep 5
for i in $(seq 1 60); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 http://127.0.0.1:18997/health || true)
  [ "$code" = "200" ] && { echo "IQ4_XS rollback lane healthy on :18997 after ${i}s"; exit 0; }
  sleep 2
done
echo "rollback lane did not become healthy; inspect: journalctl --user -u $UNIT -n 80" >&2
exit 1
