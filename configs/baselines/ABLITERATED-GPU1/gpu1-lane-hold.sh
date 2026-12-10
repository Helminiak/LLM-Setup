#!/usr/bin/env bash
# Attach a systemd-managed model lane to llama-swap's child-process lifecycle.
#
# llama-swap runs this as the model's `cmd`, so the model is on demand: the request
# starts the unit, and the process exits when the unit stops (llama-swap's cmdStop).
# The unit stays the single owner of the GPU; llama-swap never spawns llama-server
# for this model itself, so the two managers never hold the lane at the same time.
#
# Usage: gpu1-lane-hold.sh <unit>
set -u
UNIT="${1:?unit name required}"

systemctl --user start "$UNIT" || exit 1

stop_unit() { systemctl --user stop "$UNIT" >/dev/null 2>&1 || true; exit 0; }
trap stop_unit TERM INT HUP

# Stay attached through the whole lifecycle, including "deactivating", so llama-swap does not
# consider the model stopped while ExecStopPost is still handing GPU1 back to production.
while :; do
  st=$(systemctl --user show -p ActiveState --value "$UNIT" 2>/dev/null || echo unknown)
  case "$st" in
    active|activating|deactivating|reloading) sleep 2 ;;
    *) exit 0 ;;
  esac
done
