#!/usr/bin/env python3
"""Aggregate host admission for engineering workloads.

The fleet has two failure modes that look alike and are not: a worker cgroup OOM (48 GB of host RAM, one
scope, no reservation) and Basalt's engine stalls (swap page-in and direct-I/O on a huge prompt). This tool
addresses the first: a worker can currently request any amount of memory and the kernel decides at
allocation time, which means the decision is made by the OOM killer.

What it does, and deliberately does not:
  - classifies work as light / standard / heavy with a per-class ceiling, so an escalation beyond a class
    is refused rather than granted silently;
  - admits against *aggregate* headroom (MemAvailable minus everything already leased and a reserve), not
    against a per-process limit, because per-process limits are what allowed two lanes to meet at 61 GB;
  - refuses when memory or IO pressure is already elevated, because admitting into pressure converts a
    slow lane into a stalled one;
  - records a lease with an owner, an expiry and the measurement that justified it, and can release it.

It is advisory until something calls it. Nothing here is wired into the running services: deployment is a
separate, authorized step.

Usage:
  admission.py admit --class heavy --ram-gb 20 --gpu 0 --owner basalt-worker-gpu0 --minutes 60
  admission.py status
  admission.py release --id <lease-id>
"""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid

STATE = os.environ.get("ADMISSION_STATE") or os.path.expanduser("~/.local/state/admission")

# Ceilings per class. These are the numbers a class may not exceed regardless of headroom; a workload that
# needs more must be admitted as a higher class on purpose, with an owner attached.
CLASS_CEILING_GB = {"light": 4, "standard": 16, "heavy": 48}

# Never admit a heavy workload below this much free memory, whatever the arithmetic says: the reserve is
# what the rest of the fleet (guards, hindsight, the interactive session) needs to keep working.
RESERVE_GB = {"light": 4, "standard": 6, "heavy": 10}

PSI_MAX_SOME_AVG10 = {"light": 30.0, "standard": 20.0, "heavy": 10.0}
IO_PSI_MAX_AVG10 = 25.0


def _read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def mem_available_gb():
    for line in _read("/proc/meminfo").splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1048576.0
    return 0.0


def psi(name):
    for line in _read(f"/proc/pressure/{name}").splitlines():
        if line.startswith("some"):
            for tok in line.split()[1:]:
                k, v = tok.split("=")
                if k == "avg10":
                    return float(v)
    return 0.0


def gpu_free_mb(index):
    try:
        out = subprocess.run(
            ["nvidia-smi", "--id=" + str(index), "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10).stdout.strip()
        return int(out.splitlines()[0])
    except Exception:
        return None


def _leases_path():
    os.makedirs(STATE, exist_ok=True)
    return os.path.join(STATE, "leases.json")


def load_leases(now=None):
    now = now or time.time()
    try:
        with open(_leases_path()) as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return []
    return [l for l in raw if l.get("expires", 0) > now]


def save_leases(leases):
    with open(_leases_path(), "w") as f:
        json.dump(leases, f, indent=1)


def admit(workload_class, ram_gb, gpu=None, owner="", minutes=60, now=None):
    """Return (admitted: bool, verdict: dict). Never raises for a refusal."""
    now = now or time.time()
    if workload_class not in CLASS_CEILING_GB:
        return False, {"admitted": False, "reason": f"unknown class {workload_class!r}",
                       "classes": sorted(CLASS_CEILING_GB)}
    if not owner:
        return False, {"admitted": False, "reason": "an owner is required: an unattributed lease cannot be released or escalated"}

    ceiling = CLASS_CEILING_GB[workload_class]
    if ram_gb > ceiling:
        return False, {"admitted": False,
                       "reason": f"{ram_gb} GB exceeds the {workload_class} ceiling of {ceiling} GB; "
                                 f"admit it as a higher class deliberately",
                       "requested_gb": ram_gb, "class_ceiling_gb": ceiling}

    leases = load_leases(now)
    leased = sum(l.get("ram_gb", 0) for l in leases)
    avail = mem_available_gb()
    reserve = RESERVE_GB[workload_class]
    headroom = avail - leased - reserve

    verdict = {"admitted": False, "class": workload_class, "owner": owner,
               "requested_gb": ram_gb, "mem_available_gb": round(avail, 1),
               "already_leased_gb": leased, "reserve_gb": reserve,
               "headroom_gb": round(headroom, 1),
               "psi_mem_avg10": psi("memory"), "psi_io_avg10": psi("io")}

    if headroom < ram_gb:
        verdict["reason"] = (f"insufficient aggregate headroom: {headroom:.1f} GB free after "
                             f"{leased} GB leased and a {reserve} GB reserve, {ram_gb} GB requested")
        return False, verdict

    if verdict["psi_mem_avg10"] > PSI_MAX_SOME_AVG10[workload_class]:
        verdict["reason"] = (f"memory pressure already at {verdict['psi_mem_avg10']} avg10 "
                             f"(> {PSI_MAX_SOME_AVG10[workload_class]} for {workload_class}); admitting "
                             f"into pressure turns a slow lane into a stalled one")
        return False, verdict

    if verdict["psi_io_avg10"] > IO_PSI_MAX_AVG10:
        verdict["reason"] = f"IO pressure already at {verdict['psi_io_avg10']} avg10 (> {IO_PSI_MAX_AVG10})"
        return False, verdict

    if gpu is not None:
        free = gpu_free_mb(gpu)
        verdict["gpu_free_mb"] = free
        if free is not None and free < 2048:
            verdict["reason"] = f"GPU {gpu} has {free} MiB free; a lane needs 2048 MiB of headroom"
            return False, verdict

    lease = {"id": uuid.uuid4().hex[:12], "owner": owner, "class": workload_class,
             "ram_gb": ram_gb, "gpu": gpu, "granted": now, "expires": now + minutes * 60,
             "justification": {k: verdict[k] for k in ("mem_available_gb", "headroom_gb")}}
    leases.append(lease)
    save_leases(leases)
    verdict.update({"admitted": True, "reason": "admitted", "lease": lease})
    return True, verdict


def release(lease_id, now=None):
    now = now or time.time()
    leases = load_leases(now)
    kept = [l for l in leases if l["id"] != lease_id]
    save_leases(kept)
    return len(kept) != len(leases)


def status(now=None):
    now = now or time.time()
    leases = load_leases(now)
    return {"mem_available_gb": round(mem_available_gb(), 1),
            "psi_mem_avg10": psi("memory"), "psi_io_avg10": psi("io"),
            "leased_gb": sum(l.get("ram_gb", 0) for l in leases),
            "leases": leases}


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("admit")
    a.add_argument("--class", dest="cls", required=True, choices=sorted(CLASS_CEILING_GB))
    a.add_argument("--ram-gb", type=float, required=True)
    a.add_argument("--gpu", type=int)
    a.add_argument("--owner", required=True)
    a.add_argument("--minutes", type=int, default=60)
    s = sub.add_parser("status")
    s.add_argument("--json", action="store_true")
    r = sub.add_parser("release")
    r.add_argument("--id", required=True)
    args = ap.parse_args(argv)

    if args.cmd == "admit":
        ok, verdict = admit(args.cls, args.ram_gb, args.gpu, args.owner, args.minutes)
        print(json.dumps(verdict, indent=1))
        return 0 if ok else 1
    if args.cmd == "release":
        print(json.dumps({"released": release(args.id)}))
        return 0
    print(json.dumps(status(), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
