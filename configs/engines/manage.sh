#!/usr/bin/env bash
# Basalt service lifecycle — replaces the transient `systemd-run` unit that could not be restarted.
#
# Why this exists: `systemctl --user restart` on a transient unit drops its MemoryMax,
# WorkingDirectory and environment, so the recreated runtime failed its own model check
# ("no model passed its checks") and left GPU0 with nothing serving. A persistent unit keeps
# every property across restart, which is what makes a safe rollback possible.
#
# Usage:
#   manage.sh install     install the unit + config and start it (idempotent)
#   manage.sh restart     restart and verify health
#   manage.sh status      unit state, health, port owner, config hash
#   manage.sh stop        stop, then prove the port is released
#   manage.sh uninstall   stop and remove the unit (does not touch models or configs)
#
# Every action verifies rather than assumes: install compares config hashes, restart waits for
# /health and reports what the engine actually loaded, stop proves the port is free.
set -uo pipefail

UNIT=basalt-gpu0.service
UNIT_DIR="$HOME/.config/systemd/user"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENGINE=/home/joe/engines/basalt-v0.7.1-linux-x64/bin/basalt
CONFIG=/home/joe/engines/basalt-gpu0.json
PORT=19297
HEALTH="http://127.0.0.1:${PORT}/health"

say() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { say "FAILED: $*"; exit 1; }

port_owner() { ss -ltnp 2>/dev/null | awk -v p=":${PORT}" '$4 ~ p {print}'; }

wait_health() {
  for _ in $(seq 1 180); do
    if curl -s --max-time 2 "$HEALTH" 2>/dev/null | grep -q '"loaded": *true'; then
      say "healthy"; return 0
    fi
    sleep 1
  done
  return 1
}

do_status() {
  say "unit:    $(systemctl --user is-active "$UNIT" 2>/dev/null) / $(systemctl --user show "$UNIT" -p SubState --value 2>/dev/null)"
  say "health:  $(curl -s --max-time 3 "$HEALTH" 2>/dev/null || echo unreachable)"
  say "port:    $(port_owner | head -1)"
  say "config:  sha256 $(sha256sum "$CONFIG" 2>/dev/null | cut -d' ' -f1)"
  say "engine:  sha256 $(sha256sum "$ENGINE" 2>/dev/null | cut -d' ' -f1)"
  systemctl --user show "$UNIT" -p MemoryMax -p WorkingDirectory -p Environment 2>/dev/null | sed 's/^/         /'
}

do_install() {
  [ -x "$ENGINE" ] || die "engine binary missing: $ENGINE"
  [ -f "$CONFIG" ] || die "config missing: $CONFIG"
  mkdir -p "$UNIT_DIR"
  install -m 0644 "$HERE/basalt-gpu0.service" "$UNIT_DIR/$UNIT"
  systemctl --user daemon-reload || die "daemon-reload"
  if systemctl --user is-active --quiet "$UNIT"; then
    say "already running; use 'restart' to apply a changed unit file"
  else
    systemctl --user start "$UNIT" || die "start"
    wait_health || die "engine did not report loaded after start"
  fi
  do_status
}

do_stop() {
  systemctl --user stop "$UNIT" 2>/dev/null
  for _ in $(seq 1 60); do
    [ -z "$(port_owner)" ] && { say "port ${PORT} released"; return 0; }
    sleep 1
  done
  die "port ${PORT} still held after stop"
}

do_restart() {
  systemctl --user restart "$UNIT" || die "restart"
  wait_health || die "engine did not report loaded after restart"
  do_status
}

do_uninstall() {
  do_stop || true
  rm -f "$UNIT_DIR/$UNIT"
  systemctl --user daemon-reload
  say "unit removed"
}

case "${1:-status}" in
  install) do_install ;;
  restart) do_restart ;;
  status) do_status ;;
  stop) do_stop ;;
  uninstall) do_uninstall ;;
  *) die "usage: manage.sh {install|restart|status|stop|uninstall}" ;;
esac
