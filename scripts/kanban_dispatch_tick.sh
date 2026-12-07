#!/usr/bin/env bash
# Deterministic Kanban dispatch tick.
#
# Why this exists: the gateway's auto-tick intermittently fails to promote ready cards, which left
# workers idle until a human/supervisor ran `hermes kanban dispatch` by hand. That made the fleet's
# throughput depend on operator attention. This is meant to run on a timer (none is installed by
# this repository) and is safe to run repeatedly.
#
# What it enforces:
#   - mutual exclusion between ticks: a non-blocking flock on $TICK_LOCK. A tick that finds the
#     previous one still running (listing can take 60 s, dispatch 180 s, cadence is 120 s) logs
#     SKIP and exits. The kernel releases the lock when the holder exits, so a crashed tick can
#     never leave a stale lock. Child commands run with the lock fd closed, so a worker spawned by
#     `dispatch` cannot inherit and pin it.
#   - qualification lease, checked twice: at the start, and again immediately before dispatch, so
#     a lease taken while discovery was running is honoured.
#   - discovery must succeed and yield exactly one validated count > 0, or nothing is dispatched.
#   - bounded: every external command runs under `timeout`; always exits 0 so the timer keeps firing.
#   - observable: one log line per action (SKIP / DISPATCH); an idle tick with 0 ready logs nothing.
#   - idempotent: the CLI enforces the per-profile cap, so a repeated tick cannot double-spawn.
#
# What it does NOT enforce: a lease created after the second check, i.e. while `dispatch` itself is
# running, cannot stop that dispatch. A qualification harness that must be certain no dispatch is in
# flight should take the lease file and then acquire the same flock on $TICK_LOCK (blocking) before
# freezing; after that no tick can reach dispatch until the lease is removed.
set -uo pipefail

BOARD="${KANBAN_BOARD:-gsq-rco-continuous}"
STATE_DIR="${QG_STATE_DIR:-/home/joe/.local/state/qwenguard}"
LEASE="$STATE_DIR/qualification.lock"
TICK_LOCK="$STATE_DIR/dispatch-tick.flock"
LOG="$STATE_DIR/dispatch-tick.log"
HERMES="${HERMES_BIN:-hermes}"
LIST_TIMEOUT="${TICK_LIST_TIMEOUT:-60}"
DISPATCH_TIMEOUT="${TICK_DISPATCH_TIMEOUT:-180}"

mkdir -p "$STATE_DIR" 2>/dev/null || exit 0

stamp() { date '+%Y-%m-%dT%H:%M:%S%z'; }
log() { printf '%s %s\n' "$(stamp)" "$*" >> "$LOG" 2>/dev/null || true; }

lease_active() { [ -e "$LEASE" ]; }
lease_owner() { head -1 "$LEASE" 2>/dev/null | tr -cd '[:print:]' | cut -c1-200; }

rotate_log() {
    local n
    n=$(wc -l < "$LOG" 2>/dev/null) || return 0
    case "$n" in ''|*[!0-9]*) return 0 ;; esac
    if [ "$n" -gt 2000 ]; then
        tail -n 1000 "$LOG" > "$LOG.tmp" 2>/dev/null && mv "$LOG.tmp" "$LOG"
    fi
}

# 0. Mutual exclusion between ticks.
if ! command -v flock >/dev/null 2>&1; then
    log "SKIP flock unavailable; refusing to run without mutual exclusion"
    exit 0
fi
if ! exec 9>>"$TICK_LOCK"; then
    log "SKIP cannot open tick lock $TICK_LOCK"
    exit 0
fi
if ! flock -n 9; then
    log "SKIP previous tick still running"
    exit 0
fi

# 1. Qualification lease (first check).
if lease_active; then
    log "SKIP qualification lease active ($(lease_owner))"
    exit 0
fi

# 2. Discovery: listing must succeed and produce one validated count.
listing=$(timeout "$LIST_TIMEOUT" "$HERMES" kanban --board "$BOARD" list --status ready 2>/dev/null 9>&-)
rc=$?
if [ "$rc" -ne 0 ]; then
    log "SKIP ready listing failed rc=$rc"
    rotate_log
    exit 0
fi
# grep -c prints exactly one number; it exits 1 when that number is 0, which is not an error here.
ready=$(printf '%s\n' "$listing" | grep -c '▶' || true)
case "$ready" in
    ''|*[!0-9]*)
        log "SKIP ready count not numeric"
        rotate_log
        exit 0 ;;
esac
if [ "$ready" -eq 0 ]; then
    exit 0
fi

# 3. Qualification lease (second check), immediately before dispatch.
if lease_active; then
    log "SKIP qualification lease acquired during discovery ($(lease_owner)) ready=$ready"
    rotate_log
    exit 0
fi

# 4. Dispatch, bounded.
out=$(timeout "$DISPATCH_TIMEOUT" "$HERMES" kanban --board "$BOARD" dispatch 2>&1 9>&-)
rc=$?
spawned=$(printf '%s\n' "$out" | grep -cE '^  - t_' || true)
case "$spawned" in ''|*[!0-9]*) spawned="?" ;; esac
log "DISPATCH ready=$ready spawned=$spawned rc=$rc"

# 5. Keep the log bounded (last 2000 lines).
rotate_log
exit 0
