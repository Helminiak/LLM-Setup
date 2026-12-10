#!/usr/bin/env python3
"""Acquire released GPU resources under the owner's authorization, and record it verifiably.

The owner replaced the supervisor-signed handover with an independently checkable release record.
This script is what makes that record honest:

  1. refuse unless post-run acceptance is ACCEPTED (not merely present)
  2. refuse before the declared interval end, with no override
  3. stop only the qualification lanes named in the acceptance, and verify the ports and pids are
     actually gone before claiming anything is released
  4. write /home/joe/.local/state/qwenguard/HANDOVER.json in the owner-authorized schema, mode 600,
     with the acceptance file's hash and the directive's hash embedded

Dry run prints the record it would write and touches nothing.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASELINES = os.environ.get("QGSH_BASELINES", os.path.join(REPO, "configs", "baselines"))
OUTDIR = os.environ.get("QGSH_RESULTS", os.path.join(REPO, "results", "dual-gpu-ab-2026-12-07"))
RECORD = "/home/joe/.local/state/qwenguard/HANDOVER.json"
LOCK = "/home/joe/.local/state/qwenguard/qualification.lock"


def active_baseline():
    """The generation named by the ACTIVE pointer, not a constant in the code.

    The previous version pinned BASE-GSQ-001 and listed the units of a superseded
    lane generation, so a handover after any activation would have stopped the
    wrong services and written a binding for a tree that no longer serves the fleet.
    """
    p = os.path.join(BASELINES, "ACTIVE")
    if os.path.exists(p):
        with open(p) as f:
            name = f.read().strip()
        if name:
            return name
    return "BASE-GSQ-001"


ACTIVE_BASELINE = active_baseline()
MANIFEST = os.path.join(BASELINES, ACTIVE_BASELINE, "manifest.json")


def qualification_units():
    """Units the active baseline says serve its lanes; empty when it records none."""
    p = os.path.join(BASELINES, ACTIVE_BASELINE, "lanes.json")
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return [lane["unit"] for lane in json.load(f).get("lanes", [])]


DIRECTIVES = os.path.join(OUTDIR, "owner-directives")
DIRECTIVE_FILE = os.environ.get(
    "QGSH_DIRECTIVE",
    os.path.join(DIRECTIVES, "2026-12-07-continuous-engineering.md"),
)
QUALIFICATION_UNITS = qualification_units()


def sha256_path(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(8 << 20), b""):
            h.update(c)
    return h.hexdigest()


def latest_accepted(explicit=None):
    if explicit:
        try:
            rec = json.load(open(explicit))
        except Exception as e:
            print(f"REFUSED: cannot read the acceptance named on the command line: {e}")
            return None
        if rec.get("verdict") != "ACCEPTED" or rec.get("problems"):
            print(f"REFUSED: {explicit} is {rec.get('verdict')!r} with "
                  f"{len(rec.get('problems') or [])} problem(s)")
            return None
        return (os.path.basename(explicit), explicit, rec)
    best = None
    for name in sorted(os.listdir(OUTDIR)):
        if not name.startswith("POSTRUN-ACCEPTANCE-"):
            continue
        p = os.path.join(OUTDIR, name)
        try:
            rec = json.load(open(p))
        except Exception:
            continue
        if rec.get("verdict") == "ACCEPTED" and not rec.get("problems"):
            if best is None or name > best[0]:
                best = (name, p, rec)
    return best


def pid_on(port):
    out = subprocess.run(["ss", "-lntp"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if f":{port} " in line and "pid=" in line:
            return int(line.split("pid=")[1].split(",")[0])
    return None


def binding():
    """Name, manifest digest and lanes digest of the active baseline."""
    import json as _json
    baselines = os.path.dirname(os.path.dirname(MANIFEST))
    active = os.path.join(baselines, "ACTIVE")
    name = open(active).read().strip() if os.path.exists(active) else os.path.basename(
        os.path.dirname(MANIFEST))
    lanes = os.path.join(os.path.dirname(MANIFEST), "lanes.json")
    return {"baseline": name,
            "manifest_sha256": sha256_path(MANIFEST),
            "lanes_sha256": sha256_path(lanes) if os.path.exists(lanes) else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--acceptance", help="exact post-run acceptance file to consume")
    a = ap.parse_args()

    got = latest_accepted(a.acceptance)
    if not got:
        print("REFUSED: no ACCEPTED post-run acceptance record in", OUTDIR)
        print("         run tools/campaign/postrun_acceptance.py once the interval has ended")
        return 1
    name, path, acc = got
    iv = acc.get("interval") or {}
    declared = iv.get("declared") or []
    if len(declared) != 2:
        print("REFUSED: acceptance does not name a declared interval window; cannot gate the release")
        return 1
    if True:
        end = datetime.fromisoformat(f"{declared[0][:10]}T{declared[1]}:00")
        if time.time() < end.timestamp():
            left = int((end.timestamp() - time.time()) / 60)
            print(f"REFUSED: declared interval end {declared[1]} is {left} min away")
            return 1
    print(f"acceptance   {name}")
    print(f"interval     {iv.get('requests')} requests, {iv.get('failures')} failures, "
          f"{iv.get('observed_hours')} h")

    if not os.path.exists(DIRECTIVE_FILE):
        print(f"REFUSED: owner directive text missing at {DIRECTIVE_FILE}")
        return 1
    directive_sha = sha256_path(DIRECTIVE_FILE)

    # ---- release: stop the qualification lanes, then prove they are gone ----
    lanes = []
    for port in (18997, 18999):
        pid = pid_on(port)
        lanes.append({"port": port, "pid_at_release": pid})
    if a.dry_run:
        print("would stop:", QUALIFICATION_UNITS)
        for l in lanes:
            print(f"  lane :{l['port']} pid {l['pid_at_release']}")
        print("dry run — nothing stopped, no record written")
        return 0

    stop_rc = {}
    for unit in QUALIFICATION_UNITS:
        p = subprocess.run(["systemctl", "--user", "stop", unit], capture_output=True, text=True)
        stop_rc[unit] = p.returncode
    # rc 5 is "no such unit": the lane was already stopped, which is release, not failure. The
    # evidence below (port closed, unit inactive, MainPID 0) is what decides, not the exit code.
    if any(rc not in (0, 5) for rc in stop_rc.values()):
        print(f"REFUSED: stop failed {stop_rc}; no record written, lock left in place")
        return 1
    already = [u for u, rc in stop_rc.items() if rc == 5]
    if already:
        print(f"note: already absent before stop (treated as released): {already}")
    # give the ports a moment to close, then verify rather than assume
    time.sleep(6)
    released = []
    for l in lanes:
        unit = unit_of(l["port"])
        alive_pid = pid_on(l["port"])
        st = subprocess.run(["systemctl", "--user", "is-active", unit],
                            capture_output=True, text=True).stdout.strip()
        mainpid = subprocess.run(["systemctl", "--user", "show", unit, "-p", "MainPID", "--value"],
                                 capture_output=True, text=True).stdout.strip()
        released.append({
            "port": l["port"],
            "unit": unit,
            "pid_at_release": l["pid_at_release"],
            "pid_after": alive_pid,
            "unit_state": st,
            "main_pid": mainpid,
            "verified_gone": alive_pid is None and st == "inactive" and mainpid in ("0", ""),
        })
    still_up = [r["port"] for r in released if not r["verified_gone"]]
    if still_up:
        print(f"REFUSED: not released after stop: {still_up}; no record written, lock left in place")
        for r in released:
            print(f"   :{r['port']} pid_after={r['pid_after']} unit={r['unit_state']} "
                  f"mainpid={r['main_pid']}")
        return 1

    record = {
        "record": "owner_authorized_release",
        "accepted_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "authorization": {
            "owner_directive": "OWNER DIRECTIVE — CONTINUOUS ENGINEERING AND MODEL IMPROVEMENT",
            "directive_path": DIRECTIVE_FILE,
            "directive_sha256": directive_sha,
            "supersedes": "supervisor_signed_handover",
            "scope": "replace a supervisor signature with an independently verifiable "
                     "resource-release and acceptance record; retain lease exclusivity, "
                     "configuration integrity, rollback and independent acceptance",
        },
        "postrun_acceptance": {"path": path, "sha256": sha256_path(path),
                               "verdict": acc.get("verdict")},
        "baseline_manifest_sha256": sha256_path(MANIFEST),
        # the binding the gate validates: which baseline, which manifest bytes, which lane map.
        # Without it a release against one baseline would authorise lane work under another, and
        # editing lanes.json alone would silently re-point the gate (review 2026-12-09, finding 1).
        "baseline_binding": binding(),
        "lanes_released": released,
        "lease_transfer": {"to": "hermes-supervisor optimisation campaign",
                           "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                           "constraints": ["one experiment per GPU at a time",
                                           "BASE-GSQ-001 remains the comparison reference",
                                           "rollback via configs/baselines/BASE-GSQ-001/launch.sh"]},
        "evidence": {"acceptance_interval": iv.get("declared"),
                     "requests": iv.get("requests"), "failures": iv.get("failures")},
    }
    os.makedirs(os.path.dirname(RECORD), exist_ok=True)
    tmp = RECORD + ".tmp"
    with open(tmp, "w") as f:
        json.dump(record, f, indent=1)
    os.chmod(tmp, 0o600)
    os.replace(tmp, RECORD)
    print(f"wrote {RECORD} (mode 600)")

    g = subprocess.run(["/home/joe/LLM-Setup/configs/baselines/BASE-GSQ-001/handover-guard.sh",
                        "check"], capture_output=True, text=True)
    print(g.stdout.strip())
    if g.returncode != 0:
        # the record did not validate: remove it and keep the lock, so the host is not left in a
        # state where nothing is authorised and nothing records why
        try:
            os.remove(RECORD)
        except OSError:
            pass
        print("REFUSED: record did not validate; record removed, lock left in place")
        return 1

    if os.path.exists(LOCK):
        os.remove(LOCK)
        print("qualification lock removed (interval accepted, lanes released, authority recorded)")
    return 0


def unit_of(port):
    return "qwen4-lane-gpu0-nvme.service" if port == 18997 else "gsq-iq3s-262144.service"


if __name__ == "__main__":
    sys.exit(main())
