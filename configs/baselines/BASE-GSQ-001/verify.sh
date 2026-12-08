#!/usr/bin/env bash
# Entry point for BASE-GSQ-001 verification. Thin wrapper: the logic lives in verify.py so
# that no parsed value is ever handed to a shell (the previous version built shell
# assignments from Python %r output and eval'd them, which is not quoting).
#
# Usage:
#   verify.sh                  all checks except artifact hashes -> PARTIAL at best
#   verify.sh --rehash         everything, including the 57 GB of artifacts -> PASS possible
#   verify.sh 18997            another port
#   verify.sh 18997 --rehash
#
# Exit codes: 0 PASS, 2 PARTIAL, 1 FAIL, 3 EXCEPTION (--allow-pid-mismatch: identity waived,
# never a pass).
#
# --rehash is opt-in because a full read perturbs NVMe and page cache and contaminates the
# latency and disk-read measurements of any qualification running at the same time.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$HERE/verify.py" "$@"
