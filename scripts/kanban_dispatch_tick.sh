#!/usr/bin/env bash
# Deterministic Kanban dispatch tick.
#
# Why this exists: the gateway's auto-tick intermittently fails to promote ready cards, which left
# workers idle until a human/supervisor ran `hermes kanban dispatch` by hand. That made the fleet's
# throughput depend on operator attention. This runs on a timer and is safe to run repeatedly.
#
# Guarantees:
#   - respects the qualification lease: no dispatch while a frozen qualification interval is running,
#     because dispatching engineering cards would contend with the frozen lanes and contaminate it
#   - idempotent: the CLI enforces the per-profile cap, so a tick cannot double-spawn a worker
#   - never blocks: bounded timeout, always exits 0 so the timer keeps firing
#   - observable: appends one line per action to the tick log
set -uo pipefail

BOARD="${KANBAN_BOARD:-gsq-rco-continuous}"
LOCK="/home/joe/.local/state/qwenguard/qualification.lock"
LOG="/home/joe/.local/state/qwenguard/dispatch-tick.log"
STATE_DIR="$(dirname "$LOG")"
mkdir -p "$STATE_DIR"

stamp() { date '+%Y-%m-%dT%H:%M:%S%z'; }

# 1. Qualification lease: do not disturb a frozen interval.
if [ -f "$LOCK" ]; then
    echo "$(stamp) SKIP qualification lease active ($(cat "$LOCK" 2>/dev/null | head -1))" >> "$LOG"
    exit 0
fi

# 2. Only act when there is something to dispatch.
ready=$(timeout 60 hermes kanban --board "$BOARD" list --status ready 2>/dev/null | grep -c '▶' || echo 0)
if [ "${ready:-0}" -eq 0 ]; then
    exit 0
fi

# 3. Dispatch, bounded.
out=$(timeout 180 hermes kanban --board "$BOARD" dispatch 2>&1)
spawned=$(printf '%s' "$out" | grep -cE '^  - t_' || true)
echo "$(stamp) ready=$ready spawned=${spawned:-0}" >> "$LOG"

# 4. Keep the log bounded (last 2000 lines).
if [ "$(wc -l < "$LOG" 2>/dev/null || echo 0)" -gt 2000 ]; then
    tail -n 1000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
fi

exit 0
