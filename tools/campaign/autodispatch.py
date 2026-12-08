#!/usr/bin/env python3
"""Dispatch the campaign the moment resources are actually released — and never before.

Called by a systemd user timer every 2 minutes. It has no model in it: it either does nothing, or
it does the two things the owner asked to happen automatically.

Order of gates, all of them mandatory:
  1. the qualification lock must be gone — no clock arithmetic, the file is the state
  2. the handover guard must authorise (a real record bound to this baseline and these lane
     generations). A released lock WITHOUT a handover record is reported, not exploited.
  3. the dual-GSQ admission smoke must pass, so two lanes are proven to coexist in memory before
     two experiments compete for the host
  4. only then: one experiment per GPU, chosen so neither depends on the other

Every decision is appended to a log and a receipt JSON, so a silent non-dispatch is distinguishable
from a crash.
"""
import json
import os
import subprocess
import sys
import time

LOCK = "/home/joe/.local/state/qwenguard/qualification.lock"
GUARD = "/home/joe/LLM-Setup/configs/baselines/BASE-GSQ-001/handover-guard.sh"
SMOKE = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/runners/dual_gsq_smoke.py"
RUNNER = "/home/joe/LLM-Setup/tools/campaign/runner.py"
SPECS = "/home/joe/LLM-Setup/tools/campaign/specs"
STATE = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/experiments"
LOG = os.path.join(STATE, "autodispatch.log")
RECEIPT = os.path.join(STATE, "autodispatch-state.json")

# one per GPU, independent of each other
FIRST_PAIR = [
    ("gpu0", "exp-08-q8engram"),      # new engram artifact, memory + quality, server mode
    ("gpu1", "exp-01-pi-v3-s1.0"),    # newest adapter, 250/250 targets, server mode
]


def log(msg):
    os.makedirs(STATE, exist_ok=True)
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} {msg}"
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def state():
    try:
        return json.load(open(RECEIPT))
    except Exception:
        return {"phase": "waiting_lock"}


def save(s):
    os.makedirs(STATE, exist_ok=True)
    s["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    json.dump(s, open(RECEIPT, "w"), indent=1)


def main():
    s = state()
    if s.get("phase") == "done":
        return 0
    if os.path.exists(LOCK):
        if s.get("phase") != "waiting_lock":
            save({"phase": "waiting_lock"})
        return 0

    g = subprocess.run([GUARD, "check"], capture_output=True, text=True)
    if g.returncode != 0:
        # the lock is gone but authority is not: this is the exact state the owner said is not a
        # trigger. Record it once, loudly, and stop.
        if s.get("phase") != "released_without_handover":
            first = (g.stdout.strip().splitlines() or ["refused"])[0]
            log(f"LOCK RELEASED WITHOUT HANDOVER — not dispatching. guard: {first}")
            save({"phase": "released_without_handover",
                  "guard": first,
                  "lanes": subprocess.run(["ss", "-lnt"], capture_output=True,
                                          text=True).stdout.count(":189" )})
        return 0

    if s.get("phase") in ("waiting_lock", "released_without_handover"):
        log("handover authorised and lock released — running dual-GSQ admission smoke")
        r = subprocess.run([sys.executable, SMOKE], capture_output=True, text=True, timeout=1800)
        ok = r.returncode == 0
        log(f"admission smoke rc={r.returncode} {'PASS' if ok else 'FAIL'}: "
            f"{(r.stdout or r.stderr).strip().splitlines()[-1][:160] if (r.stdout or r.stderr) else ''}")
        if not ok:
            save({"phase": "admission_failed", "smoke_rc": r.returncode,
                  "smoke_tail": (r.stdout + r.stderr).strip().splitlines()[-6:]})
            return 1
        save({"phase": "admitted", "smoke_rc": 0})
        s = state()
    if s.get("phase") == "admitted":
        save({"phase": "dispatching", "pair": [p[1] for p in FIRST_PAIR]})
        log("dispatching first pair: " + ", ".join(f"{g}={i}" for g, i in FIRST_PAIR))
        procs = []
        for gpu, sid in FIRST_PAIR:
            spec = os.path.join(SPECS, sid + ".json")
            p = subprocess.Popen([sys.executable, RUNNER, "--spec", spec],
                                 stdout=open(os.path.join(STATE, f"{sid}.log"), "w"),
                                 stderr=subprocess.STDOUT)
            procs.append((sid, p))
            log(f"started {sid} on {gpu} pid={p.pid}")
        codes = {sid: p.wait() for sid, p in procs}
        log(f"first pair finished: {codes}")
        save({"phase": "done", "pair": [p[1] for p in FIRST_PAIR], "exit_codes": codes})
    return 0


if __name__ == "__main__":
    sys.exit(main())
