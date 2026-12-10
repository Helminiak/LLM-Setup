#!/usr/bin/env bash
# GPU1 lane handoff — take the lane for the abliterated unit.
#
# GPU1 has exactly one resident at a time. The standing owner is
# gsq-lane-gpu1-mtp002.service (:18999, BASE-GSQ-002). This script drains it, stops it,
# and waits until the VRAM is actually released before the caller starts llama-server.
# Fail-closed: any doubt exits non-zero and the caller does not start.
#
# Usage: gpu1-lane-take.sh <caller-label> <owning-unit>
set -u
LABEL="${1:?caller label required}"
OWN_UNIT="${2:?owning unit required}"
PROD_UNIT=gsq-lane-gpu1-mtp002.service
PROD_PORT=18999
STATE=/home/joe/.local/state/inference-lane-lease
LOCK="$STATE/gpu1.lane.lock"
CLAIM="$STATE/gpu1.claim"
LEDGER="$STATE/transitions.jsonl"
FREE_MIB=2000
mkdir -p "$STATE" || exit 1

log() { printf '%s %s\n' "$(date -Is)" "$*"; }
gpu1_used() { nvidia-smi --id=1 --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | tr -d ' '; }
ledger() {
  printf '{"ts":"%s","event":"%s","label":"%s","owner":"%s","gpu1_used_mib":"%s","prod_active":"%s"}\n' \
    "$(date -Is)" "$1" "$LABEL" "$OWN_UNIT" "$(gpu1_used)" "$(systemctl --user is-active "$PROD_UNIT" 2>/dev/null)" >>"$LEDGER"
}
fail() { log "TAKE-FAIL: $*"; ledger "take-failed"; exit 1; }

# Exclusive lane transition lock (serialises every handoff on GPU1).
exec 9>>"$LOCK" || fail "cannot open lane lock"
flock -w 240 9 || fail "another lane transition holds the GPU1 lock for 240 s"

# 0) A different lane unit already claims GPU1.
if [ -r "$CLAIM" ]; then
  holder=$(cat "$CLAIM" 2>/dev/null)
  if [ -n "${holder:-}" ] && [ "$holder" != "$OWN_UNIT" ] &&
     [ "$(systemctl --user is-active "$holder" 2>/dev/null)" = active ]; then
    fail "GPU1 is claimed by active unit '$holder'"
  fi
fi

# 1) Refuse if something that is not the production lane already occupies GPU1.
used=$(gpu1_used)
[ -n "${used:-}" ] || fail "nvidia-smi gave no reading for GPU1"
prod_active=$(systemctl --user is-active "$PROD_UNIT" 2>/dev/null)
if [ "$prod_active" != active ] && [ "${used:-0}" -ge "$FREE_MIB" ]; then
  fail "GPU1 holds ${used} MiB but $PROD_UNIT is '$prod_active' — unknown resident, not taking the lane"
fi

# 1b) Refuse if the retired qualification lanes or the candidate port are in use.
for u in qwen4-lane-gpu1.service qwen4-lane-gpu0.service; do
  [ "$(systemctl --user is-active "$u" 2>/dev/null)" = active ] && fail "$u is active and owns a lane; not taking GPU1"
done
if ss -ltn 2>/dev/null | grep -qE '(^|[[:space:]])(127\.0\.0\.1|\*|0\.0\.0\.0):18998[[:space:]]'; then
  fail "port 18998 is already bound by another process"
fi

# 2) Drain: never stop the production lane under an in-flight request.
if [ "$prod_active" = active ]; then
  busy=2
  for _ in $(seq 1 120); do
    busy=$(curl -sf -m 3 "http://127.0.0.1:${PROD_PORT}/slots" 2>/dev/null |
      /usr/bin/python3 -c 'import json,sys
try:
    print(int(any(s.get("is_processing") for s in json.load(sys.stdin))))
except Exception:
    print(2)' 2>/dev/null)
    [ "${busy:-2}" = 0 ] && break
    [ "${busy:-2}" = 2 ] && break
    sleep 1
  done
  [ "${busy:-2}" != 1 ] || fail "production lane still processing a request after the 120 s drain window"

  log "stopping $PROD_UNIT"
  systemctl --user stop "$PROD_UNIT" || fail "systemctl stop $PROD_UNIT failed"
fi

# 3) Wait for the VRAM to actually come back. The campaign's first candidate load died
#    here: it began 3 s after the stop and could not allocate 15.9 GB.
for i in $(seq 1 90); do
  used=$(gpu1_used)
  if [ -n "${used:-}" ] && [ "$used" -lt "$FREE_MIB" ]; then
    log "GPU1 free (${used} MiB) after ${i}s"
    printf '%s\n' "$OWN_UNIT" >"$CLAIM"
    ledger "lane-taken"
    exit 0
  fi
  sleep 1
done
fail "GPU1 still holds ${used:-?} MiB after 90 s; not starting the candidate"
