#!/usr/bin/env python3
"""Sample host and GPU state while arms run, so resource claims are measured, not asserted.

Writes one JSON line per interval: per-GPU utilisation and VRAM, host memory, swap, PSI (the
pressure signal that actually predicts a stall), and NVMe read bytes so paging shows up as I/O
rather than as a mystery slowdown.
"""
import json
import os
import subprocess
import time

from paths import STATE, location

OUT = location("CAMPAIGN_RESOURCE_OUT", os.path.join(STATE, "resource-samples.jsonl"))
DURATION = 4 * 3600
INTERVAL = 5


def sh(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def gpus():
    out = sh("nvidia-smi --query-gpu=index,utilization.gpu,memory.used,memory.total,"
             "power.draw,temperature.gpu --format=csv,noheader,nounits")
    rows = []
    for line in out.splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 6:
            rows.append({"index": int(p[0]), "util": int(float(p[1])), "vram_mib": int(float(p[2])),
                         "vram_total_mib": int(float(p[3])), "power_w": float(p[4]),
                         "temp_c": int(float(p[5]))})
    return rows


def mem():
    d = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":", 1)
        d[k] = int(v.split()[0])
    return {"mem_total_gib": round(d["MemTotal"] / 1048576, 2),
            "mem_available_gib": round(d["MemAvailable"] / 1048576, 2),
            "swap_total_gib": round(d["SwapTotal"] / 1048576, 2),
            "swap_used_gib": round((d["SwapTotal"] - d["SwapFree"]) / 1048576, 2)}


def psi():
    out = {}
    for res in ("cpu", "memory", "io"):
        try:
            for line in open(f"/proc/pressure/{res}"):
                if line.startswith("some"):
                    parts = dict(x.split("=") for x in line.split()[1:])
                    out[f"psi_{res}_some"] = round(float(parts["avg10"]), 2)
        except OSError:
            pass
    return out


def nvme():
    for line in open("/proc/diskstats"):
        f = line.split()
        if len(f) > 13 and f[2] in ("nvme0n1", "nvme1n1"):
            return {f"read_sectors_{f[2]}": int(f[5])}
    return {}


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    end = time.time() + DURATION
    with open(OUT, "a") as f:
        while time.time() < end:
            rec = {"ts": round(time.time(), 2)}
            rec.update(mem())
            rec.update(psi())
            rec.update(nvme())
            rec["gpus"] = gpus()
            f.write(json.dumps(rec) + "\n")
            f.flush()
            time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
