#!/usr/bin/env bash
# Basalt service lifecycle — replaces the transient `systemd-run` unit that could not be restarted.
#
# Why this exists: `systemctl --user restart` on a transient unit drops its MemoryMax,
# WorkingDirectory and environment, so the recreated runtime failed its own model check
# ("no model passed its checks") and left GPU0 with nothing serving. A persistent unit keeps
# every property across restart, which is what makes a safe rollback possible.
#
# Usage:
#   manage.sh install     install the unit and start it if nothing owns the port (idempotent)
#   manage.sh restart     restart and prove the new process serves
#   manage.sh status      unit state, health, port owner, artifact hashes, effective limits
#   manage.sh stop        stop, then prove the port is released
#   manage.sh uninstall   stop and remove the unit (does not touch models or configs)
#
# Every action verifies rather than assumes. In particular:
#   * a port probe that cannot run is a FAILURE, never "free";
#   * health means HTTP 200 + JSON with the expected model + a listener whose PID is the unit's
#     MainPID — not the presence of a substring;
#   * restart refuses to run against an installed unit that differs from the repository copy;
#   * install refuses to start a second engine when anything else already owns the port.
set -uo pipefail

UNIT=basalt-gpu0.service
UNIT_DIR="$HOME/.config/systemd/user"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENGINE=/home/joe/engines/basalt-v0.7.1-linux-x64/bin/basalt
CONFIG=/home/joe/engines/basalt-gpu0.json
EXPECT_MODEL=qwen4-35b-a3b
PORT=19297

say() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { say "FAILED: $*"; exit 1; }

# Listeners on exactly $PORT. Returns 1 (not 0-with-empty-output) when the probe itself fails,
# so a sandbox or missing netlink support can never be read as "port free".
# No listener is a SUCCESS with empty output. A probe that cannot run is rc 1 and must be treated
# as unknown by callers. (Under `set -o pipefail` a grep miss returns 1, which is why the match is
# captured and `|| true`-ed rather than left as the function's status.)
port_owner_pids() {
  local out rows pids
  out=$(ss -ltnpH "sport = :${PORT}" 2>&1) || { say "port probe failed: $out"; return 1; }
  rows=$(printf '%s' "$out" | grep -c . || true)
  pids=$(printf '%s' "$out" | grep -oE 'pid=[0-9]+' | cut -d= -f2 | sort -u || true)
  # A listener row with no pid (process info unavailable, e.g. another user or a restricted
  # kernel) is OCCUPIED-BUT-UNIDENTIFIED, not free. Returning empty here would let `stop` claim
  # release and let `install` start a second engine on a held port.
  if [ "${rows:-0}" -gt 0 ] && [ -z "$pids" ]; then
    say "listener present on :${PORT} but no pid could be extracted" >&2
    return 3
  fi
  printf '%s' "$pids"
}

# 0 = free, 1 = occupied, 2 = unknown (caller must treat unknown as failure, never as free)
port_is_free() {
  local pids rc
  pids=$(port_owner_pids); rc=$?
  [ "$rc" = 0 ] || return 2          # probe failed (1) or unidentified listener (3) -> unknown
  [ -z "$pids" ] && return 0
  return 1
}

unit_main_pid() { systemctl --user show "$UNIT" -p MainPID --value 2>/dev/null; }

# Health = HTTP 200, JSON body, expected model, and the listener is this unit's MainPID.
health_ok() {
  local body code pid main
  body=$(curl -s --max-time 3 -w '\n%{http_code}' "http://127.0.0.1:${PORT}/health" 2>/dev/null) || return 1
  code=$(printf '%s' "$body" | tail -1)
  [ "$code" = "200" ] || return 1
  printf '%s' "$body" | head -n -1 | python3 -c '
import json,sys
try:
    d=json.load(sys.stdin)
except Exception:
    raise SystemExit(1)
raise SystemExit(0 if d.get("model")==sys.argv[1] and d.get("loaded") is True else 1)
' "$EXPECT_MODEL" || return 1
  pid=$(port_owner_pids) || return 1
  main=$(unit_main_pid)
  [ -n "$pid" ] && [ -n "$main" ] && [ "$pid" = "$main" ]
}

wait_health() {
  for _ in $(seq 1 180); do
    if health_ok; then say "healthy (model $EXPECT_MODEL, pid $(unit_main_pid))"; return 0; fi
    systemctl --user is-active --quiet "$UNIT" || { say "unit left active state"; return 1; }
    sleep 1
  done
  return 1
}

installed_unit_stale() {
  local want got
  want=$(sha256sum "$HERE/basalt-gpu0.service" | cut -d' ' -f1)
  got=$(sha256sum "$UNIT_DIR/$UNIT" 2>/dev/null | cut -d' ' -f1)
  [ "$want" != "$got" ]
}

do_status() {
  say "unit:    $(systemctl --user is-active "$UNIT" 2>/dev/null) / $(systemctl --user show "$UNIT" -p SubState --value 2>/dev/null)"
  say "health:  $(health_ok && echo ok || echo 'NOT ok')"
  say "port:    $(port_owner_pids 2>/dev/null | tr '\n' ' ')"
  say "mainpid: $(unit_main_pid)"
  say "config:  sha256 $(sha256sum "$CONFIG" 2>/dev/null | cut -d' ' -f1)"
  say "engine:  sha256 $(sha256sum "$ENGINE" 2>/dev/null | cut -d' ' -f1)"
  installed_unit_stale && say "unit:    installed copy DIFFERS from $HERE/basalt-gpu0.service" \
                        || say "unit:    installed copy matches repository"
  systemctl --user show "$UNIT" -p MemoryMax -p MemorySwapMax -p WorkingDirectory -p Environment \
    -p Restart -p StartLimitBurst -p StartLimitIntervalUSec 2>/dev/null | sed 's/^/         /'
}

do_install() {
  [ -x "$ENGINE" ] || die "engine binary missing: $ENGINE"
  [ -f "$CONFIG" ] || die "config missing: $CONFIG"

  local occupied rc
  port_is_free; rc=$?
  if [ "$rc" != "0" ]; then
    [ "$rc" = "2" ] && die "cannot determine who owns :${PORT}; refusing to install"
    occupied=$(port_owner_pids)
    if systemctl --user is-active --quiet "$UNIT" && [ "$occupied" = "$(unit_main_pid)" ]; then
      say "already served by this unit (pid $occupied)"
    else
      die ":${PORT} is owned by pid ${occupied}, which is not this unit; refusing to start a second engine"
    fi
  fi

  mkdir -p "$UNIT_DIR"
  install -m 0644 "$HERE/basalt-gpu0.service" "$UNIT_DIR/$UNIT"
  systemctl --user daemon-reload || die "daemon-reload"

  if systemctl --user is-active --quiet "$UNIT"; then
    say "unit active; unit file refreshed. Run 'restart' to apply it (not done implicitly)."
  else
    systemctl --user start "$UNIT" || die "start"
    wait_health || die "engine did not serve the expected model after start"
  fi
  do_status
}

do_stop() {
  systemctl --user stop "$UNIT" || say "stop returned non-zero (continuing to verify the port)"
  local rc
  for _ in $(seq 1 60); do
    port_is_free; rc=$?
    [ "$rc" = 0 ] && { say "port ${PORT} released"; return 0; }
    [ "$rc" = 2 ] && die "cannot determine who owns :${PORT}; treating stop as unverified"
    sleep 1
  done
  die "port ${PORT} still held after stop (pids: $(port_owner_pids 2>/dev/null | tr '\n' ' '))"
}

do_restart() {
  installed_unit_stale && die "installed unit differs from the repository copy; run 'install' first (a restart would use the stale unit)"
  systemctl --user restart "$UNIT" || die "restart"
  wait_health || die "engine did not serve the expected model after restart"
  do_status
}

do_uninstall() {
  do_stop || say "stop did not verify; removing the unit anyway"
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
