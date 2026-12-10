# shellcheck shell=bash disable=SC2034
# Sourced by launch.sh and rollback.sh. Read-only checks only: nothing here writes, starts or
# stops anything. Every check fails closed — an answer that cannot be established is a refusal.
#
#   port_owners PORT     print the unique pids listening on :PORT on ANY address (127.0.0.1,
#                        0.0.0.0, [::], *), one per line; nothing when the port is free.
#                        rc 3: ss failed. rc 4: a listener exists whose pid is not visible.
#   lease_held           rc 0 if the qualification lease exists (file or dangling link).
#   guard_check          run the handover guard; rc 0 only for a valid record.

GATE_STATE_DIR=/home/joe/.local/state/qwenguard   # fixed on purpose: no env override
GATE_LEASE="$GATE_STATE_DIR/qualification.lock"
# The unit name the handover guard binds to for the :18999 qualification lane. launch.sh uses
# this name; tools/handover_guard.py LANES must carry the same string (tested).
GATE_GSQ_UNIT=gsq-lane-gpu1-mtp002

port_owners() {
  local port="$1" out line pids="" p
  out=$(ss -lntpH "sport = :$port" 2>/dev/null) || return 3
  while IFS= read -r line; do
    [ -n "$line" ] || continue
    p=$(printf '%s\n' "$line" | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u) || true
    [ -n "$p" ] || return 4
    pids="$pids"$'\n'"$p"
  done <<<"$out"
  printf '%s\n' "$pids" | sed '/^$/d' | sort -u
}

lease_held() { [ -e "$GATE_LEASE" ] || [ -L "$GATE_LEASE" ]; }

guard_check() { "$GATE_HERE/handover-guard.sh" check; }
