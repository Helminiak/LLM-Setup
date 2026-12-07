#!/usr/bin/env bash
# Restore the IQ4_XS reference lane on GPU0 (:18997). Companion to BASE-GSQ-001.
#
# Revised after independent review: the first version started whatever unit happened to be
# installed and accepted any HTTP 200 as success. That proves neither identity nor
# configuration — an already-running unrelated lane also answers 200.
#
# This version:
#   1. installs the unit archived in units/ (so rollback no longer depends on untracked state)
#   2. refuses to start if something else already owns :18997, rather than "succeeding" on it
#   3. after start, verifies the MODEL PATH, CONTEXT and BINARY HASH of the serving process
#      against manifest.json's rollback block
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNIT=qwen4-lane-gpu0-nvme.service
UNITDIR="${HOME}/.config/systemd/user"
PORT=18997

echo "== 1. install archived units =="
mkdir -p "$UNITDIR"
for f in "$HERE"/units/*.service; do
  [ -f "$f" ] || continue
  install -m 0644 "$f" "$UNITDIR/$(basename "$f")"
  echo "   installed $(basename "$f")"
done
systemctl --user daemon-reload

echo "== 2. check port ownership before starting =="
owner=$(ss -lntpH 2>/dev/null | awk -v p="127.0.0.1:$PORT" '$4==p' | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
if [ -n "${owner:-}" ]; then
  running=$(systemctl --user show "$UNIT" -p MainPID --value 2>/dev/null || echo "")
  if [ "$owner" = "$running" ]; then
    echo "   :$PORT already owned by $UNIT (pid $owner); verifying instead of restarting"
  else
    echo "REFUSING: :$PORT is owned by pid $owner, not by $UNIT (MainPID '${running:-none}')." >&2
    echo "Stop that lane explicitly first; do not let a rollback silently adopt another process." >&2
    exit 2
  fi
fi

echo "== 3. start if not running =="
if ! systemctl --user is-active --quiet "$UNIT"; then
  systemctl --user enable --now "$UNIT"
fi

echo "== 4. wait for health =="
ok=0
for _ in $(seq 1 60); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "http://127.0.0.1:$PORT/health" || true)
  [ "$code" = "200" ] && { ok=1; break; }
  sleep 2
done
if [ "$ok" != "1" ]; then
  echo "rollback lane did not become healthy; inspect: journalctl --user -u $UNIT -n 80" >&2
  exit 1
fi

echo "== 5. verify identity against manifest rollback block (not just health) =="
python3 - "$HERE/manifest.json" "$PORT" <<'PY'
import hashlib, json, os, subprocess, sys, urllib.request
manifest, port = sys.argv[1], int(sys.argv[2])
m = json.load(open(manifest))["rollback"]
props = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/props", timeout=10).read())
g = props.get("default_generation_settings") or {}
want_model = m["artifacts"]["model"]["path"]
want_ctx = m["settings"]["ctx"]
fail = 0

def chk(name, got, want):
    global fail
    ok = got == want
    print(f"  {name:<22} {'PASS' if ok else 'FAIL'}  {got!r}{'' if ok else ' vs ' + repr(want)}")
    if not ok:
        fail = 1

chk("model_path", props.get("model_path"), want_model)
chk("n_ctx", g.get("n_ctx"), want_ctx)

# binary of the serving process, resolved from the socket owner rather than assumed
ss = subprocess.run(["ss", "-lntpH"], capture_output=True, text=True).stdout
pid = None
for line in ss.splitlines():
    f = line.split()
    if len(f) >= 4 and f[3] == f"127.0.0.1:{port}" and "pid=" in line:
        pid = int(line.split("pid=")[1].split(",")[0]); break
if pid is None:
    print("  serving_pid            FAIL  no socket owner"); fail = 1
else:
    exe = os.path.realpath(f"/proc/{pid}/exe")
    sha = hashlib.sha256(open(exe, "rb").read()).hexdigest()
    chk("binary_sha256", sha, m.get("binary_sha256") or m.get("engine_sha256") or
        json.load(open(manifest))["runtime"]["binary"]["sha256"])
sys.exit(1 if fail else 0)
PY
rc=$?
if [ "$rc" != "0" ]; then
  echo "ROLLBACK VERIFICATION FAILED: the lane answers but is not the recorded configuration." >&2
  exit 1
fi
echo "ROLLBACK OK: IQ4_XS reference lane serving the recorded configuration on :$PORT"
