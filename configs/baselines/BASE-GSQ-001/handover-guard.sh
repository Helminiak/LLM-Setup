#!/usr/bin/env bash
# Authority gate for lane mutation after a supervisor handover.
#
# Supervisor A has not handed over. Ownership of the qualification interval, the GPU leases and
# LLM-Setup integration authority remain A's until A records an acknowledgement that passes
# validation. This wrapper exists so authority is a checkable fact, not a convention in a prompt.
#
# v2 after independent review. The first version had five real bypasses:
#   - `"false"`, `[false]` and `1` are truthy, so `not d.get(k)` accepted them as approvals;
#   - a record stayed valid forever, across lane restarts and baseline changes;
#   - the marker was read through symlinks with no ownership or mode check;
#   - `python3` came from PATH, so a substituted interpreter could exit 0;
#   - an omitted subcommand defaulted to `status`, which exited 0.
# All logic now lives in tools/handover_guard.py, and this wrapper pins the interpreter.
#
#   check   exit 0 only for a valid, fresh, baseline-bound and lane-bound record
#   status  human-readable; non-zero when the record is not sufficient
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY=/usr/bin/python3
[ -x "$PY" ] || { echo "REFUSED: pinned interpreter $PY is missing" >&2; exit 1; }
exec "$PY" "$HERE/tools/handover_guard.py" "$@"
