#!/usr/bin/env bash
# Dispatch the post-endurance batch:
#   ENG04 (exact-integer aggregation, discriminating) on both workers
#   plus ENG01 repeats to convert "51/51 on one run" into a rate.
#
# Creates cards, seeds workspaces, dispatches, then prints what is running.
set -uo pipefail
BOARD=gsq-rco-continuous
WP=/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/dualgpu/wp
WSROOT=/home/joe/.hermes/kanban/boards/$BOARD/workspaces

mk() {  # mk <title> <assignee> <body-file> <seed-dir|-> -> prints task id
  local title="$1" who="$2" body="$3" seed="$4" id
  id=$(hermes kanban --board "$BOARD" create "$title" --assignee "$who" \
        --priority 90 --body-file "$body" --json 2>/dev/null \
       | python3 -c "import json,sys;print(json.load(sys.stdin)['id'])")
  if [ "$seed" != "-" ]; then
    mkdir -p "$WSROOT/$id"
    cp "$seed"/* "$WSROOT/$id"/ 2>/dev/null || true
  fi
  echo "$id"
}

echo "creating ENG04 cards..."
A4=$(mk "ENG04 exact integer aggregation, no float ($(date +%H%M)) A" qwen4-worker-gpu0 "$WP/eng04_card.txt" -)
B4=$(mk "ENG04 exact integer aggregation, no float ($(date +%H%M)) B" gsq-worker-gpu1  "$WP/eng04_card.txt" -)
echo "  ENG04 A=$A4  B=$B4"

echo "creating ENG01 repeat cards (same spec, to measure repeatability)..."
A1=$(mk "ENG01 repeat - liquidity + aggressor ($(date +%H%M)) A" qwen4-worker-gpu0 "$WP/liquidity_card.txt" -)
B1=$(mk "ENG01 repeat - liquidity + aggressor ($(date +%H%M)) B" gsq-worker-gpu1  "$WP/liquidity_card.txt" -)
echo "  ENG01r A=$A1  B=$B1"

echo "dispatching..."
hermes kanban --board $BOARD dispatch 2>&1 | grep -E 'Spawned|t_' | head -6
echo
echo "ids: ENG04=$A4,$B4  ENG01repeat=$A1,$B1"
