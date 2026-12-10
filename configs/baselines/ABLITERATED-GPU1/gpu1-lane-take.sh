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

# 0) Another lane owns the claim. Strict: any claim that is not ours blocks the take until
# gpu1-lane-restore.sh clears it, whatever state that unit happens to report.
if [ -r "$CLAIM" ]; then
  holder=$(cat "$CLAIM" 2>/dev/null)
  if [ -n "${holder:-}" ] && [ "$holder" != "$OWN_UNIT" ]; then
    fail "GPU1 is claimed by '$holder' (claim not cleared); refusing to take the lane"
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
if ss -ltn 2>/dev/null | grep -qE '(^|[[:space:]])(127\.0\.0\.1|\*|0\.0\.0\.0):18996[[:space:]]'; then
  fail "port 18996 is already bound by another process"
fi

# 2) Drain: never stop the production lane under an in-flight request. Strict parse: only three
# consecutive readings that explicitly say is_processing is false count as idle. A transport
# error, a malformed body or a missing field is unknown and therefore fail-closed.
if [ "$prod_active" = active ]; then
  idle=0
  for _ in $(seq 1 120); do
    busy=$(curl -sf -m 3 "http://127.0.0.1:${PROD_PORT}/slots" 2>/dev/null |
      /usr/bin/python3 -c 'import json,sys
try:
    s=json.load(sys.stdin)
    f=[x for x in s if "is_processing" in x]
    print("1" if (len(f)!=len(s) or any(x["is_processing"] is not False for x in f) or not s) else "0")
except Exception:
    print("2")' 2>/dev/null)
    case "${busy:-2}" in
      0) idle=$((idle+1)); [ "$idle" -ge 3 ] && break ;;
      *) idle=0; sleep 1 ;;
    esac
  done
  [ "$idle" -ge 3 ] || fail "production lane never reported three consecutive explicit idle readings (last=$busy)"

  log "stopping $PROD_UNIT"
  systemctl --user stop "$PROD_UNIT" || fail "systemctl stop $PROD_UNIT failed"
fi

# 3) Wait for the VRAM to actually come back. The campaign's first candidate load died
#    here: it began 3 s after the stop and could not allocate 15.9 GB.
for i in $(seq 1 90); do
  used=$(gpu1_used)
  uuid=$(nvidia-smi --id=1 --query-gpu=uuid --format=csv,noheader 2>/dev/null | tr -d ' ')
  apps=$(nvidia-smi --query-compute-apps=gpu_uuid --format=csv,noheader 2>/dev/null | grep -c "${uuid:-none}")
  if [ -n "${used:-}" ] && [ "$used" -lt "$FREE_MIB" ] && [ "${apps:-1}" -eq 0 ]; then
    log "GPU1 free (${used} MiB, 0 compute apps) after ${i}s"
    printf '%s\n' "$OWN_UNIT" >"$CLAIM"
    ledger "lane-taken"
    exit 0
  fi
  sleep 1
done
fail "GPU1 still holds ${used:-?} MiB after 90 s; not starting the candidate"
