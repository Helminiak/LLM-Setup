#!/usr/bin/env bash
# GPU1 lane handoff — hand the lane back to the standing production unit.
#
# Runs as ExecStopPost of the optional lanes, so a crash, a failed start, a manual stop
# or a llama-swap unload all restore the production lane. Bounded and idempotent.
#
# Usage: gpu1-lane-restore.sh <caller-label> <owning-unit>
set -u
LABEL="${1:-unknown}"
OWN_UNIT="${2:-unknown}"
PROD_UNIT=gsq-lane-gpu1-mtp002.service
PROD_PORT=18999
STATE=/home/joe/.local/state/inference-lane-lease
LOCK="$STATE/gpu1.lane.lock"
CLAIM="$STATE/gpu1.claim"
LEDGER="$STATE/transitions.jsonl"
FREE_MIB=2000

log() { printf '%s %s\n' "$(date -Is)" "$*"; }
gpu1_used() { nvidia-smi --id=1 --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | tr -d ' '; }
ledger() {
  printf '{"ts":"%s","event":"%s","label":"%s","owner":"%s","gpu1_used_mib":"%s","prod_active":"%s"}\n' \
    "$(date -Is)" "$1" "$LABEL" "$OWN_UNIT" "$(gpu1_used)" "$(systemctl --user is-active "$PROD_UNIT" 2>/dev/null)" >>"$LEDGER"
}

exec 9>>"$LOCK" 2>/dev/null || { log "RESTORE-WARN: cannot open lane lock; continuing"; }
flock -w 120 9 2>/dev/null

# Only the unit that currently claims the lane may hand it back.
if [ -r "$CLAIM" ] && [ "$(cat "$CLAIM" 2>/dev/null)" != "$OWN_UNIT" ]; then
  log "RESTORE-SKIP: lane claim is '$(cat "$CLAIM")', not '$OWN_UNIT'"
  exit 0
fi

# 1) Wait for this lane's VRAM to go away.
for i in $(seq 1 90); do
  used=$(gpu1_used)
  [ -n "${used:-}" ] && [ "$used" -lt "$FREE_MIB" ] && break
  sleep 1
done
if [ "${used:-99999}" -ge "$FREE_MIB" ]; then
  log "RESTORE-FAIL: GPU1 still holds ${used} MiB; production not restarted"
  ledger "restore-failed"
  exit 1
fi

rm -f "$CLAIM"

# 2) Restore production if it is not already up.
if [ "$(systemctl --user is-active "$PROD_UNIT" 2>/dev/null)" != active ]; then
  log "starting $PROD_UNIT"
  systemctl --user start "$PROD_UNIT" || { ledger "restore-failed"; exit 1; }
fi

# 3) Wait for the production endpoint to answer.
for i in $(seq 1 300); do
  if curl -sf -m 3 "http://127.0.0.1:${PROD_PORT}/health" >/dev/null 2>&1; then
    log "production lane $PROD_UNIT ready after ${i}s"
    ledger "lane-restored"
    exit 0
  fi
  sleep 1
done
log "RESTORE-FAIL: $PROD_UNIT did not become healthy in 300 s"
ledger "restore-failed"
exit 1
