#!/usr/bin/env bash
# Guard for any future lane mutation. Absent marker == no authority to touch the lanes.
#
# Supervisor A has not handed over. Ownership of the qualification interval, the GPU leases
# and LLM-Setup integration authority remain A's until A records an acknowledgement. This
# script exists so that authority is a checkable fact rather than a convention in a prompt.
#
# Usage:
#   handover-guard.sh check     <= exit 0 only if a valid handover record exists
#   handover-guard.sh status    <= human-readable state, always exit 0
#
# The marker is created by A (or by the owner), never by this campaign. It must name the
# evidence A completed, so a bare `touch` cannot manufacture authority.
set -uo pipefail
MARKER=/home/joe/.local/state/qwenguard/HANDOVER.json

status() {
  if [ -f "$MARKER" ]; then
    echo "HANDOVER RECORDED: $MARKER"
    python3 - "$MARKER" <<'PY'
import json, sys, time
try:
    d = json.load(open(sys.argv[1]))
except Exception as e:
    print(f"  INVALID: unreadable/non-JSON ({e}) -> treat as NOT handed over"); raise SystemExit(3)
req = ["acknowledged_by", "acknowledged_at", "endurance_qualification", "post_run_acceptance",
       "frozen_config_preserved", "integration_authority", "gpu_leases_released"]
missing = [k for k in req if not d.get(k)]
print("  acknowledged_by      ", d.get("acknowledged_by"))
print("  acknowledged_at      ", d.get("acknowledged_at"))
for k in req[2:]:
    print(f"  {k:21}", d.get(k))
if missing:
    print(f"  INCOMPLETE: missing/empty {missing} -> NOT a valid handover")
    raise SystemExit(3)
print("  VALID")
PY
    return $?
  fi
  echo "HANDOVER NOT RECORDED: $MARKER does not exist."
  echo "  Interpretation: supervisor A retains the qualification interval, the GPU leases and"
  echo "  LLM-Setup integration authority. No lane stop/restart/reconfiguration, no lock removal"
  echo "  and no merge to main is authorised on this side."
  return 1
}

case "${1:-status}" in
  check)  status >/dev/null 2>&1; rc=$?; [ "$rc" = "0" ] || { echo "REFUSED: no valid handover record ($MARKER)"; exit 1; }; exit 0 ;;
  status) status; exit 0 ;;
  *) echo "usage: $0 [check|status]" >&2; exit 2 ;;
esac
