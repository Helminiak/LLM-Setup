#!/usr/bin/env python3
"""Endurance telemetry sampler: <=5 minute intervals, per the mandatory gate.

Records per GPU VRAM/util/temp/power, host RAM, swap, both lane health codes,
systemd unit state, and server RSS for each lane.
"""
import csv, json, os, subprocess, sys, time, urllib.request

OUT = sys.argv[1] if len(sys.argv) > 1 else "telemetry.csv"
INTERVAL = int(sys.argv[2]) if len(sys.argv) > 2 else 120
END = float(sys.argv[3]) if len(sys.argv) > 3 else time.time() + 4 * 3600

def sh(c):
    try:
        return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception as e:
        return f"ERR:{e}"

def health(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
            return r.status
    except Exception:
        return 0

def rss(pid):
    try:
        for line in open(f"/proc/{pid}/status"):
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    except Exception:
        pass
    return None

fields = ["ts", "iso", "gpu0_mib", "gpu1_mib", "gpu0_util", "gpu1_util",
          "gpu0_temp", "gpu1_temp", "gpu0_w", "gpu1_w",
          "mem_total_g", "mem_avail_g", "swap_used_g",
          "h18997", "h18999", "unit_gpu0", "unit_gpu1", "rss_gpu0_kb", "rss_gpu1_kb"]
new = not os.path.exists(OUT)
f = open(OUT, "a", newline="")
w = csv.DictWriter(f, fieldnames=fields)
if new:
    w.writeheader()

g0pid = sh("systemctl --user show qwen4-lane-gpu0.service -p MainPID --value")
g1pid = sh("systemctl --user show gsq-iq3s-262144.service -p MainPID --value")

while time.time() < END:
    g = sh("nvidia-smi --query-gpu=index,memory.used,utilization.gpu,temperature.gpu,power.draw --format=csv,noheader,nounits")
    rows = {}
    for line in g.splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 5:
            rows[p[0]] = p[1:]
    m = sh("free -b | awk '/^Mem:/{print $2, $7} /^Swap:/{print $3}'").split()
    rec = {
        "ts": round(time.time(), 1),
        "iso": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "gpu0_mib": rows.get("0", ["", "", "", ""])[0], "gpu0_util": rows.get("0", ["", "", "", ""])[1],
        "gpu0_temp": rows.get("0", ["", "", "", ""])[2], "gpu0_w": rows.get("0", ["", "", "", ""])[3],
        "gpu1_mib": rows.get("1", ["", "", "", ""])[0], "gpu1_util": rows.get("1", ["", "", "", ""])[1],
        "gpu1_temp": rows.get("1", ["", "", "", ""])[2], "gpu1_w": rows.get("1", ["", "", "", ""])[3],
        "mem_total_g": round(int(m[0]) / 2**30, 2) if len(m) > 0 else None,
        "mem_avail_g": round(int(m[1]) / 2**30, 2) if len(m) > 1 else None,
        "swap_used_g": round(int(m[2]) / 2**30, 2) if len(m) > 2 else None,
        "h18997": health(18997), "h18999": health(18999),
        "unit_gpu0": sh("systemctl --user is-active qwen4-lane-gpu0.service"),
        "unit_gpu1": sh("systemctl --user is-active gsq-iq3s-262144.service"),
        "rss_gpu0_kb": rss(g0pid), "rss_gpu1_kb": rss(g1pid),
    }
    w.writerow(rec); f.flush()
    print(json.dumps({k: rec[k] for k in ("iso", "gpu0_mib", "gpu1_mib", "h18997", "h18999", "swap_used_g", "mem_avail_g")}), flush=True)
    time.sleep(INTERVAL)
f.close()
