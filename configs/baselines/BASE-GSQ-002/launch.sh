#!/usr/bin/env bash
# Start the BASE-GSQ-002 specialist lane on :18999.
#
# Unlike BASE-GSQ-001's launcher, which built a transient unit from an argv it owned, the
# qualified 002 configuration lives in the persistent unit gsq-lane-gpu1-mtp002.service.
# Starting that unit is the whole launch: duplicating its argv here would let the launcher
# and the service drift apart, which is the failure this baseline exists to avoid.
#
# Read-only preflight from tools/lane_gate.sh: every check fails closed.
set -euo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=tools/lane_gate.sh
. "$HERE/tools/lane_gate.sh"
GATE_HERE="$HERE/tools"

refuse() { printf 'REFUSED: %s\n' "$*" >&2; exit 1; }

PORT=18999
UNIT="$GATE_GSQ_UNIT"

guard_check || refuse "handover guard rejected the current release record"

if lease_held; then refuse "qualification lease is held; a campaign owns the lane"; fi

owners=$(port_owners "$PORT") || refuse "cannot establish who owns :$PORT"
[ -z "$owners" ] || refuse ":$PORT is already owned by pid(s) $(echo "$owners" | tr '\n' ' ')"

systemctl --user start "$UNIT.service" || refuse "could not start $UNIT.service"

for _ in $(seq 1 60); do
  if curl -sf -m 2 "http://127.0.0.1:$PORT/v1/models" >/dev/null 2>&1; then
    printf '%s ready on :%s pid %s\n' "$UNIT" "$PORT" \
      "$(systemctl --user show "$UNIT.service" -p MainPID --value)"
    exit 0
  fi
  sleep 2
done

refuse "$UNIT.service did not answer on :$PORT within 120 s"
