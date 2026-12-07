#!/usr/bin/env bash
# Final engineering acceptance for the frozen qualification configuration.
#
# Run ONLY after the 4-hour interval closes and the lease is released. Uses the identical frozen
# configuration that was measured during the interval: same lanes, same aliases, same worker profiles.
# Nothing here changes a model, a lane or a service.
#
# Acceptance is graded by hidden suites (runners/grade_rounds.py), never by a worker's self-report.
set -uo pipefail

BOARD=gsq-rco-continuous
WP=/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/dualgpu/wp

echo "== preconditions =="
date '+%Y-%m-%dT%H:%M:%S%z'
for p in 18997 18999 19097 19098; do
    printf "  :%s " "$p"
    curl -s -o /dev/null -w "%{http_code}\n" --max-time 5 "http://127.0.0.1:$p/health"
done
echo "  lanes:"
curl -s --max-time 5 http://127.0.0.1:18997/v1/models | python3 -c 'import json,sys;print("   gpu0",json.load(sys.stdin)["data"][0]["id"])'
curl -s --max-time 5 http://127.0.0.1:18999/v1/models | python3 -c 'import json,sys;print("   gpu1",json.load(sys.stdin)["data"][0]["id"])'

echo "== releasing qualification lease =="
rm -f /home/joe/.local/state/qwenguard/qualification.lock
echo "  lease removed; dispatch tick may act again"

echo "== dispatching acceptance cards =="
for spec in "ENG01:liquidity_card.txt" "ENG04:eng04_card.txt"; do
    t=${spec%%:*}; f=${spec#*:}
    for pair in "qwen4-worker-gpu0:A" "gsq-worker-gpu1:B"; do
        who=${pair%%:*}; lbl=${pair#*:}
        hermes kanban --board "$BOARD" create "FINAL ACCEPTANCE $t post-qualification ($lbl)" \
            --assignee "$who" --priority 95 --body-file "$WP/$f" >/dev/null 2>&1
    done
done
hermes kanban --board "$BOARD" dispatch 2>&1 | grep -cE 'Spawned'

echo "== waiting for completion (manual ticks every 20s, max 25 min) =="
for i in $(seq 1 75); do
    sleep 20
    left=$(hermes kanban --board "$BOARD" list --status ready 2>/dev/null | grep -c '▶' || true)
    run=$(hermes kanban --board "$BOARD" list --status running 2>/dev/null | grep -c '●' || true)
    hermes kanban --board "$BOARD" dispatch >/dev/null 2>&1
    [ "$left" -eq 0 ] && [ "$run" -eq 0 ] && { echo "  drained after $((i*20))s"; break; }
done

echo "== grading with hidden suites =="
cd /home/joe/wt-closeout/results/dual-gpu-ab-2026-12-07/runners && python3 grade_rounds.py 2>&1 | tail -12
