#!/bin/sh
# Mutual-exclusion switch for the two MacBook Air inference engines.
# Both cannot be resident on 16 GB: with MLX loaded only ~0.67 GB is available.
# Usage: engine-switch.sh status|mlx|magnitude
set -u

MLX_PY="$HOME/mlx312/bin/python"
MAG_BIN="$HOME/.magnitude/bin/magnitude"
MLX_PORT=10240
MAG_PORT=10100

mlx_pid() { pgrep -f "mlx_lm server .*--port ${MLX_PORT}" | head -1; }
mag_pid() { pgrep -f "magnitude serve" | head -1; }

port_up() { curl -s -m 2 "http://127.0.0.1:$1/v1/models" >/dev/null 2>&1 || curl -s -m 2 "http://127.0.0.1:$1/health" >/dev/null 2>&1; }

wait_until() { # wait_until <seconds> <cmd...>
  n=$1; shift
  i=0
  while [ "$i" -lt "$n" ]; do
    if "$@" >/dev/null 2>&1; then return 0; fi
    sleep 1; i=$((i+1))
  done
  return 1
}

stop_mlx() {
  p=$(mlx_pid); [ -n "$p" ] || return 0
  kill "$p" 2>/dev/null
  wait_until 30 sh -c "! kill -0 $p 2>/dev/null" || { echo "ERROR: MLX pid $p did not exit"; return 1; }
  wait_until 20 sh -c "! curl -s -m 1 http://127.0.0.1:${MLX_PORT}/v1/models >/dev/null 2>&1" || true
  echo "stopped MLX pid $p"
}

stop_mag() {
  p=$(mag_pid); [ -n "$p" ] || return 0
  kill "$p" 2>/dev/null
  wait_until 30 sh -c "! kill -0 $p 2>/dev/null" || { echo "ERROR: Magnitude pid $p did not exit"; return 1; }
  wait_until 20 sh -c "! curl -s -m 1 http://127.0.0.1:${MAG_PORT}/health >/dev/null 2>&1" || true
  echo "stopped Magnitude pid $p"
}

start_mlx() {
  p=$(mlx_pid); [ -n "$p" ] && { echo "MLX already running pid $p"; return 0; }
  sh "$HOME/agent-work/restart_mlx.sh" >/dev/null
  wait_until 90 sh -c "curl -s -m 2 http://127.0.0.1:${MLX_PORT}/v1/models >/dev/null 2>&1" || { echo "ERROR: MLX did not become ready"; return 1; }
  echo "started MLX pid $(mlx_pid) on :${MLX_PORT}"
}

start_mag() {
  p=$(mag_pid); [ -n "$p" ] && { echo "Magnitude already running pid $p"; return 0; }
  mkdir -p "$HOME/.magnitude/logs"
  nohup "$MAG_BIN" serve > "$HOME/.magnitude/logs/serve.log" 2>&1 &
  wait_until 90 sh -c "curl -s -m 2 http://127.0.0.1:${MAG_PORT}/health >/dev/null 2>&1" || { echo "ERROR: Magnitude did not become ready"; return 1; }
  echo "started Magnitude pid $(mag_pid) on :${MAG_PORT}"
}

case "${1:-status}" in
  status)
    echo "mlx_pid=$(mlx_pid) port_${MLX_PORT}=$(port_up ${MLX_PORT} && echo up || echo down)"
    echo "magnitude_pid=$(mag_pid) port_${MAG_PORT}=$(port_up ${MAG_PORT} && echo up || echo down)"
    ;;
  mlx)
    stop_mag || exit 1
    start_mlx || exit 1
    ;;
  magnitude)
    stop_mlx || exit 1
    start_mag || exit 1
    ;;
  *)
    echo "usage: $0 status|mlx|magnitude" >&2
    exit 2
    ;;
esac
