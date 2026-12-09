#!/usr/bin/env python3
"""Close the Q8-vs-BF16 Engram memory gap with measured memory, not an inference about file size.

Loads one lane (given spec), samples the server's own and the system's memory while a fixed
workload runs, then stops the lane. Two specs differing only in `ple` produce the comparison.

Sampled every second, per PID:
  /proc/<pid>/status      VmRSS, VmSwap, VmHWM
  /proc/<pid>/smaps_rollup Pss, Private_Dirty, Anonymous, Shared_Clean
System:
  /proc/meminfo           MemAvailable, SwapFree/Cached
  /proc/vmstat            pswpin/pswpout, pgmajfault
  /proc/diskstats         sectors read/written for the root device
  /proc/pressure/memory   some/full avg10
  /proc/pressure/io       some/full avg10
Deliberately not sampled: GPU VRAM (nvidia-smi per-process is in the receipt through the lane's own
report) — the question is host memory and swap, which is what the Q8 table is supposed to change.

  mem_arm.py --spec specs/exp-36-engram-bf16-mem.json --label engram-bf16
  mem_arm.py --spec specs/exp-37-engram-q8-mem.json   --label engram-q8
"""
import argparse
import json
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import runner  # noqa: E402
from bench_arm import PROMPTS, preflight_owner_directed  # noqa: E402


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def karma(path, key):
    m = re.search(rf"^{key}:\s+(\d+)(?:\s+kB)?$", read(path), re.M)
    return int(m.group(1)) if m else None


def sample(pid, dev):
    st = f"/proc/{pid}/status"
    roll = f"/proc/{pid}/smaps_rollup"
    mem = {}
    for k in ("VmRSS", "VmSwap", "VmHWM", "VmSize"):
        v = karma(st, k)
        mem[k] = v
    for k in ("Pss", "Private_Dirty", "Private_Clean", "Anonymous", "Shared_Clean"):
        mem[k] = karma(roll, k)
    sysmem = {k: karma("/proc/meminfo", k) for k in ("MemAvailable", "SwapFree", "SwapTotal", "MemTotal")}
    vm = read("/proc/vmstat")
    def vk(name):
        m = re.search(rf"^{name}\s+(\d+)$", vm, re.M)
        return int(m.group(1)) if m else None
    sectors = None
    for line in read("/proc/diskstats").splitlines():
        p = line.split()
        if len(p) > 13 and p[2] == dev:
            sectors = {"read": int(p[5]), "written": int(p[9])}
            break
    def psi(kind):
        txt = read(f"/proc/pressure/{kind}")
        return txt.strip().replace("\n", " | ") if txt else None
    return {"ts": round(time.time(), 2), "pid_mem": mem, "system": sysmem,
            "vmstat": {"pswpin": vk("pswpin"), "pswpout": vk("pswpout"), "pgmajfault": vk("pgmajfault")},
            "disk": sectors, "psi_memory": psi("memory"), "psi_io": psi("io")}


def root_dev():
    out = os.popen("findmnt -no SOURCE /").read().strip()
    return os.path.basename(out).replace("/dev/", "")


def lane_pid(port):
    out = os.popen("ss -lntp").read()
    for line in out.splitlines():
        if f":{port} " in line and "pid=" in line:
            return int(line.split("pid=")[1].split(",")[0])
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--workload-tokens", type=int, default=512)
    ap.add_argument("--workload-reps", type=int, default=2)
    ap.add_argument("--idle-seconds", type=float, default=8.0)
    ap.add_argument("--owner-directive", required=True)
    ap.add_argument("--out-dir", default=os.path.join(os.path.dirname(runner.STATE)))
    a = ap.parse_args()
    from bench_arm import bench_once
    spec = runner.resolve_spec_paths(json.load(open(a.spec)))
    authority = preflight_owner_directed(spec, a.owner_directive)
    port = spec["port"]
    unit = runner.start_lane(spec)
    rec = {"arm": a.label, "spec": spec, "authority": authority, "unit": unit,
           "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "dev": root_dev()}
    samples, stop = [], threading.Event()
    try:
        t_load = runner.wait_health(port)
        pid = lane_pid(port)
        rec.update({"load_s": round(t_load, 1), "pid": pid})
        print(f"lane up in {t_load:.0f}s pid={pid}", flush=True)

        def loop():
            while not stop.is_set():
                if pid and os.path.exists(f"/proc/{pid}"):
                    samples.append(sample(pid, rec["dev"]))
                time.sleep(1.0)

        th = threading.Thread(target=loop, daemon=True)
        th.start()
        time.sleep(a.idle_seconds)  # settle after load, before the workload
        load_mark = len(samples)
        bench = []
        for rep in range(a.workload_reps):
            for i, p in enumerate(PROMPTS):
                try:
                    r = bench_once(port, p, a.workload_tokens)
                except Exception as e:
                    r = {"error": repr(e)[:200]}
                r.update({"prompt_idx": i, "rep": rep})
                bench.append(r)
                print(f"  work[{i}]r{rep} {json.dumps(r)[:150]}", flush=True)
        time.sleep(5)
        stop.set()
        th.join(timeout=5)

        def peak(key, sub):
            vals = [s[sub][key] for s in samples if s[sub].get(key) is not None]
            return {"start": vals[0] if vals else None, "peak": max(vals) if vals else None,
                    "end": vals[-1] if vals else None, "n": len(vals)}

        rec["memory"] = {
            "VmRSS_kB": peak("VmRSS", "pid_mem"),
            "VmSwap_kB": peak("VmSwap", "pid_mem"),
            "Pss_kB": peak("Pss", "pid_mem"),
            "Anonymous_kB": peak("Anonymous", "pid_mem"),
            "Private_Dirty_kB": peak("Private_Dirty", "pid_mem"),
            "MemAvailable_kB": peak("MemAvailable", "system"),
            "SwapFree_kB": peak("SwapFree", "system"),
        }
        first, last = samples[0], samples[-1]
        rec["brackets"] = {
            "pswpin_delta": (last["vmstat"]["pswpin"] or 0) - (first["vmstat"]["pswpin"] or 0),
            "pswpout_delta": (last["vmstat"]["pswpout"] or 0) - (first["vmstat"]["pswpout"] or 0),
            "pgmajfault_delta": (last["vmstat"]["pgmajfault"] or 0) - (first["vmstat"]["pgmajfault"] or 0),
            "disk_read_sectors_delta": ((last["disk"] or {}).get("read", 0)
                                        - (first["disk"] or {}).get("read", 0)),
            "psi_memory_last": last["psi_memory"],
            "psi_io_last": last["psi_io"],
            "samples": len(samples),
            "samples_during_workload_start_index": load_mark,
        }
        rec["workload"] = bench
        print(json.dumps({k: rec["memory"][k]["peak"] for k in rec["memory"]}), flush=True)
        print(json.dumps(rec["brackets"]), flush=True)
    finally:
        stop.set()
        runner.stop_lane(unit, port)
    rec["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    os.makedirs(a.out_dir, exist_ok=True)
    path = os.path.join(a.out_dir, f"{a.label}-{time.strftime('%Y%m%dT%H%M%S')}.json")
    json.dump(rec, open(path, "w"), indent=1)
    print(f"written {path}")


if __name__ == "__main__":
    main()
