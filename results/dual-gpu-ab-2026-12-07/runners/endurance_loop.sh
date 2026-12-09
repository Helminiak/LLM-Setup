#!/usr/bin/env bash
# Endurance soak: repeat the frozen 17-case suite on one lane until END_EPOCH.
# Every rep is a complete independent sample; failures are recorded, never dropped.
set -uo pipefail
PORT="$1"; MODEL="$2"; LABEL="$3"; OUT="$4"; END="$5"
D=/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/dualgpu
rep=0
while [ "$(date +%s)" -lt "$END" ]; do
  rep=$((rep+1))
  python3 "$D/suite_runner.py" --port "$PORT" --model "$MODEL" \
      --label "$LABEL" --rep "$rep" --out "$OUT" >> "$OUT.log" 2>&1
done
echo "ENDURANCE LOOP FINISHED label=$LABEL reps=$rep" >> "$OUT.log"
