#!/usr/bin/env bash
# Timed release sequence, run once at the end of the endurance interval.
#
# Nothing here is on a timer that could fire early: the acceptance tool re-checks the declared end
# itself, and the release tool refuses unless acceptance is ACCEPTED. This wrapper only orders the
# steps and keeps a log.
set -uo pipefail
ROOT=${CAMPAIGN_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)}
ROOT=$(cd -- "$ROOT" && pwd) || exit 1
STATE=${CAMPAIGN_STATE:-$ROOT/results/dual-gpu-ab-2026-12-07/experiments}
[[ "$STATE" = /* ]] || STATE="$ROOT/$STATE"
LOG=$STATE/release-sequence.log
mkdir -p "$(dirname "$LOG")"
say() { echo "$(date -Is) $*" | tee -a "$LOG"; }

say "waiting for the declared interval end (19:56:00 ET)"
while [ "$(date +%H%M)" -lt 1956 ]; do sleep 15; done
sleep 20
say "interval end passed; running post-run acceptance with full rehash"

cd "$ROOT" || exit 1
# run once and keep the real exit code: piping straight into tee would give us tee's status
OUT=$(mktemp)
/usr/bin/python3 tools/campaign/postrun_acceptance.py > "$OUT" 2>&1
RC=$?
tail -6 "$OUT" | tee -a "$LOG"
if [ $RC -ne 0 ]; then
  say "acceptance returned $RC — stopping, no release, no dispatch"
  exit 1
fi
say "acceptance accepted"
# pin the exact file just produced: "newest ACCEPTED" could pick up an older pass if this one failed
ACC_FILE=$(sed -n 's/^written //p' "$OUT" | tail -1)
[ -n "$ACC_FILE" ] || { say "acceptance wrote no record path — stopping"; exit 1; }
say "acceptance file: $ACC_FILE"

say "acquiring released GPUs"
if ! /usr/bin/python3 tools/campaign/release_record.py --acceptance "$ACC_FILE" 2>&1 | tee -a "$LOG" | tail -8; then
  say "release refused — stopping, no dispatch"
  exit 1
fi

say "triggering campaign dispatch"
/usr/bin/python3 tools/campaign/autodispatch.py 2>&1 | tee -a "$LOG" | tail -20
say "release sequence finished"
