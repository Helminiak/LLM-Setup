#!/usr/bin/env bash
# Restore the IQ4_XS reference lane on GPU0 (:18997). Companion to BASE-GSQ-001.
#
# Revision history from independent review:
#   v1  started whatever unit happened to be installed and accepted any HTTP 200.
#   v2  installed EVERY archived unit (including qwenguard-gpu1.service) and ran daemon-reload
#       BEFORE its ownership refusal, so a refused run still overwrote live unit files; it used
#       `enable --now`, and its pipefail ownership probe aborted silently on a free port.
#   v3  (this) performs every check read-only first and writes nothing unless all pass:
#         1. port ownership on any address, fail-closed on ambiguity (ss error, hidden pid,
#            multiple owners, or an owner that is not the rollback unit's MainPID)
#         2. qualification lease absent
#         3. handover guard `check` exits 0
#       Only then is the ONE rollback unit installed (refused if a different file is already
#       there), and it is started with `start`, never `enable`.
#   After start, the serving process's model path, context and binary hash are verified
#   against manifest.json's rollback block.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GATE_HERE="$HERE"
# shellcheck source=tools/lane_gate.sh
. "$HERE/tools/lane_gate.sh"
UNIT=qwen4-lane-gpu0-nvme.service
SRC="$HERE/units/$UNIT"
UNITDIR="${HOME}/.config/systemd/user"
PORT=18997
PY=/usr/bin/python3

refuse() { echo "REFUSING: $*" >&2; echo "No file was written and no unit was touched." >&2; exit 2; }

echo "== 1. port ownership (read-only) =="
if owners=$(port_owners "$PORT"); then :; else
  rc=$?
  [ "$rc" = 3 ] && refuse "cannot inspect listening sockets; ownership of :$PORT is unknown"
  refuse "a listener on :$PORT has no visible pid; ownership is ambiguous"
fi
n=$(printf '%s' "$owners" | grep -c . || true)
already=0
if [ "$n" -gt 1 ]; then
  refuse ":$PORT has multiple owners: $(echo $owners)"
elif [ "$n" = 1 ]; then
  running=$(systemctl --user show "$UNIT" -p MainPID --value 2>/dev/null) || running=""
  if [ "$owners" = "$running" ]; then
    echo "   :$PORT already owned by $UNIT (pid $owners); verifying only, no install or start"
    already=1
  else
    refuse ":$PORT is owned by pid $owners, not by $UNIT (MainPID '${running:-none}'). Stop that lane explicitly first."
  fi
else
  echo "   :$PORT is free"
fi

if [ "$already" = 0 ]; then
  echo "== 2. qualification lease and handover authority (read-only) =="
  lease_held && refuse "qualification lease present at $GATE_LEASE"
  guard_check || refuse "handover guard did not authorise lane mutation"

  echo "== 3. install the rollback unit only =="
  [ -f "$SRC" ] || refuse "archived unit missing: $SRC"
  dest="$UNITDIR/$UNIT"
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    cmp -s "$SRC" "$dest" || refuse "$dest exists and differs from the archived unit; not overwriting it"
    echo "   $UNIT already installed and identical"
  else
    mkdir -p "$UNITDIR"
    install -m 0644 "$SRC" "$dest"
    systemctl --user daemon-reload
    echo "   installed $UNIT"
  fi

  echo "== 4. start (not enable) =="
  systemctl --user is-active --quiet "$UNIT" || systemctl --user start "$UNIT"
fi

echo "== 5. wait for health =="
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

echo "== 6. verify identity against manifest rollback block (not just health) =="
# Inside `if !`, so a verification failure reaches the message below instead of set -e
# terminating the script silently at the heredoc.
if ! "$PY" - "$HERE/manifest.json" "$PORT" <<'PY'
import hashlib, json, os, subprocess, sys, urllib.request
manifest, port = sys.argv[1], int(sys.argv[2])
doc = json.load(open(manifest))
m = doc["rollback"]
props = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/props", timeout=10).read())
g = props.get("default_generation_settings") or {}
fail = 0

def chk(name, got, want):
    global fail
    ok = got == want
    print(f"  {name:<22} {'PASS' if ok else 'FAIL'}  {got!r}{'' if ok else ' vs ' + repr(want)}")
    if not ok:
        fail = 1

chk("model_path", props.get("model_path"), m["artifacts"]["model"]["path"])
chk("n_ctx", g.get("n_ctx"), m["settings"]["ctx"])

ss = subprocess.run(["ss", "-lntpH", f"sport = :{port}"], capture_output=True, text=True)
pids = {int(t.split(",")[0]) for t in ss.stdout.split("pid=")[1:]} if ss.returncode == 0 else set()
if len(pids) != 1:
    print(f"  serving_pid            FAIL  owners {sorted(pids)} (ss rc={ss.returncode})"); fail = 1
else:
    pid = pids.pop()
    h = hashlib.sha256()
    with open(f"/proc/{pid}/exe", "rb") as fx:
        for chunk in iter(lambda: fx.read(4 << 20), b""):
            h.update(chunk)
    chk("binary_sha256", h.hexdigest(), doc["runtime"]["binary"]["sha256"])
sys.exit(1 if fail else 0)
PY
then
  echo "ROLLBACK VERIFICATION FAILED: the lane answers but is not the recorded configuration." >&2
  exit 1
fi
echo "ROLLBACK OK: IQ4_XS reference lane serving the recorded configuration on :$PORT"
