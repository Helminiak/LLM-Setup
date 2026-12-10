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

exec 9>>"$LOCK" 2>/dev/null || { log "RESTORE-FAIL: cannot open lane lock; not mutating shared lane state"; exit 1; }
flock -w 120 9 || { log "RESTORE-FAIL: another transition holds the GPU1 lock for 120 s; lane left as-is"; exit 1; }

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

# 2) Restore production, with retries. ExecStopPost is the last hook, so a failed start must
# leave a loud marker rather than a silent empty lane.
ok=0
# Two independent attempts, each with its own budget, inside an overall wall clock that stays
# well clear of the unit's TimeoutStopSec (900 s): 2x180 s of attempts + 120 s lock + 90 s VRAM
# = 570 s worst case. Every systemctl call is itself bounded, so a hung start cannot eat the
# second attempt.
OVERALL=$(( $(date +%s) + 450 ))
for attempt in 1 2; do
  [ "$(date +%s)" -lt "$OVERALL" ] || break
  if [ "$(systemctl --user is-active "$PROD_UNIT" 2>/dev/null)" != active ]; then
    log "starting $PROD_UNIT (attempt $attempt)"
    timeout 60 systemctl --user start "$PROD_UNIT" 2>/dev/null || true
  fi
  ATTEMPT_END=$(( $(date +%s) + 180 ))
  while [ "$(date +%s)" -lt "$ATTEMPT_END" ] && [ "$(date +%s)" -lt "$OVERALL" ]; do
    if curl -sf -m 2 "http://127.0.0.1:${PROD_PORT}/health" >/dev/null 2>&1; then
      ok=1; log "production lane $PROD_UNIT healthy (attempt $attempt)"; break
    fi
    sleep 2
  done
  [ "$ok" = 1 ] && break
  sleep 3
done
if [ "$ok" = 1 ]; then
  ledger "lane-restored"
  exit 0
fi
printf 'GPU1 has no healthy resident: %s did not come up within the 420 s restore budget at %s\n' "$PROD_UNIT" "$(date -Is)" >"$STATE/RESTORE-FAILED"
log "RESTORE-FAIL: $PROD_UNIT not healthy within the restore budget; marker written"
ledger "restore-failed"
exit 1
