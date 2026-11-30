#!/usr/bin/env bash
# Serialize isolated qualification on the 5090FE GPU pair after the owned transfers.
set -euo pipefail
umask 077

if [[ $# != 1 ]]; then
  printf '%s\n' "Usage: $0 OUTPUT_DIRECTORY" >&2
  exit 2
fi
root=$1
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
mkdir -p -- "$root"

for unit in commissioning-basalt-download-20261130 commissioning-signal-download-20261130; do
  while systemctl --user is-active --quiet "$unit.service"; do
    sleep 15
  done
done

for role in gsq-coder gyro-l-abl deepseek basalt-iq4-xs basalt-q4-k-xl signal strata; do
  if [[ -e "$root/$role" ]]; then
    printf 'Existing receipt directory preserved: %s\n' "$root/$role"
    continue
  fi
  memory=54G
  if [[ $role == deepseek || $role == strata ]]; then
    memory=48G
  fi
  unit="commissioning-128k-20261130-$role"
  if ! systemd-run --user --wait --collect --unit="$unit" \
    --property=KillMode=control-group --property=RuntimeMaxSec=5400 \
    --property=MemoryMax="$memory" --property=MemorySwapMax=2G \
    /usr/bin/python3 "$here/run_commissioning_128k.py" "$role" "$root/$role"; then
    printf 'Check result and journal for %s\n' "$unit"
  fi
done
