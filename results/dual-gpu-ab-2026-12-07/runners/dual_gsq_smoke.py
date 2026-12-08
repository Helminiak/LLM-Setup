#!/usr/bin/env python3
"""Dual-GSQ (or any two-lane) residency smoke test.

Purpose: prove or refute that two independent llama-server lanes can serve concurrently
with adequate headroom BEFORE any experiment is admitted. Two lanes on one host share
page cache, so RSS double-counts shared model pages: PSS is the honest number and is
reported alongside RSS.

Usage:
    dual_gsq_smoke.py --telemetry-only         # collect host/GPU state, send nothing
    dual_gsq_smoke.py --lanes 19097,19098 --rounds 5 --label dual-gsq-001

Requests are issued to both lanes in genuinely overlapping threads, so this measures
concurrency, not two sequential runs. Writes a JSON receipt next to the other results.
"""
import argparse, json, os, statistics, subprocess, threading, time, urllib.request

THRESHOLDS = {
    "vram_mib_per_lane": 26_000,     # observed single-lane peaks are 24.8-25.2 GiB
    "mem_available_gib_min": 6.0,
    "psi_full_avg10_max": 10.0,      # per-mille -> percent
    "swap_growth_gib_max": 2.0,
    "lane_pss_gib_max": 12.0,        # single-lane sustained ~8 GiB; two lanes must stay bounded
}


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()


def meminfo():
    d = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":", 1)
        d[k] = int(v.strip().split()[0])
    return d


def psi():
    out = {}
    for line in open("/proc/pressure/memory"):
        parts = line.split()
        out[parts[0]] = float(parts[1].split("=")[1])
    return out


def gpu_state():
    csv = sh("nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader,nounits")
    rows = []
    for line in csv.splitlines():
        i, used, util = [x.strip() for x in line.split(",")]
        rows.append({"index": int(i), "used_mib": int(used), "util_pct": int(util)})
    return rows


def lane_pids(ports):
    """Map port -> llama-server pid via ss, then read smaps_rollup."""
    out = {}
    ss = sh("ss -lntp 2>/dev/null")
    for port in ports:
        pid = None
        for line in ss.splitlines():
            if f":{port} " in line and "pid=" in line:
                pid = int(line.split("pid=")[1].split(",")[0])
                break
        rec = {"port": port, "pid": pid}
        if pid:
            rss = pss = shared = 0
            try:
                for line in open(f"/proc/{pid}/smaps_rollup"):
                    if line.startswith("Rss:"):
                        rss = int(line.split()[1])
                    elif line.startswith("Pss:"):
                        pss = int(line.split()[1])
                    elif line.startswith("Shared_Clean:"):
                        shared = int(line.split()[1])
            except OSError:
                pass
            rec.update({"rss_gib": round(rss / 1048576, 2),
                        "pss_gib": round(pss / 1048576, 2),
                        "shared_clean_gib": round(shared / 1048576, 2)})
        out[port] = rec
    return out


def resolve_upstreams(ports):
    """Map each request port to the llama-server port it proxies to.

    The guards are not on a fixed offset from their upstream (gpu0 19097->18997,
    gpu1 19098->18999), so read QG_UPSTREAM out of the guard unit rather than guessing.
    """
    units = sh("systemctl --user list-units --type=service --state=running --no-legend "
               "--plain 'qwenguard-*' | awk '{print $1}'").split()
    mapping = {}
    for u in units:
        env = sh(f"systemctl --user show {u} -p Environment --value")
        kv = dict(x.split("=", 1) for x in env.split() if "=" in x)
        try:
            lp = int(kv.get("QG_PORT", 0))
            up = int(kv["QG_UPSTREAM"].rsplit(":", 1)[1])
            mapping[lp] = up
        except (KeyError, ValueError):
            continue
    return [mapping.get(p, p) for p in ports]


def snapshot(ports, upstreams=None):
    mi = meminfo()
    return {
        "ts": time.time(),
        "mem_available_gib": round(mi["MemAvailable"] / 1048576, 2),
        "swap_used_gib": round((mi["SwapTotal"] - mi["SwapFree"]) / 1048576, 2),
        "psi": psi(),
        "gpus": gpu_state(),
        "lanes": lane_pids(upstreams or ports),
    }


def health(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
            return r.status
    except Exception as e:
        return f"err:{e.__class__.__name__}"


def one_request(port, prompt, max_tokens, timeout=900):
    body = json.dumps({"model": "local", "messages": [{"role": "user", "content": prompt}],
                       "max_tokens": max_tokens, "stream": False}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read())
        usage = d.get("usage", {})
        msg = (d.get("choices") or [{}])[0].get("message", {})
        return {"port": port, "ok": True, "wall_s": round(time.time() - t0, 2),
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "finish": (d.get("choices") or [{}])[0].get("finish_reason"),
                "content_chars": len((msg.get("content") or "")),
                "reasoning_chars": len((msg.get("reasoning_content") or ""))}
    except Exception as e:
        return {"port": port, "ok": False, "wall_s": round(time.time() - t0, 2),
                "error": f"{e.__class__.__name__}: {e}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lanes", default="19097,19098")
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--label", default="dual-smoke")
    ap.add_argument("--telemetry-only", action="store_true")
    ap.add_argument("--upstreams", default=None,
                    help="comma ports of the llama-server processes to measure PSS on "
                         "(default: resolved from each guard unit QG_UPSTREAM)")
    ap.add_argument("--out-dir", default="/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/results")
    a = ap.parse_args()
    ports = [int(p) for p in a.lanes.split(",")]
    upstreams = ([int(p) for p in a.upstreams.split(",")] if a.upstreams
                 else resolve_upstreams(ports))

    receipt = {"label": a.label, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
               "lanes": ports, "upstreams": upstreams, "thresholds": THRESHOLDS, "mode": "telemetry-only" if a.telemetry_only else "load"}

    pre = snapshot(ports, upstreams)
    receipt["pre"] = pre
    receipt["health_pre"] = {str(p): health(p) for p in ports}

    if a.telemetry_only:
        receipt["verdict"] = "TELEMETRY ONLY (no load issued)"
    else:
        # Deliberately different prompt shapes so both lanes are doing real work while
        # the other is also active; long context on alternate rounds exercises the
        # memory-mapped expert path that is the actual dual-residency risk.
        filler = "The quick brown fox jumps over the lazy dog. " * 40
        results = []
        samples = []
        for rnd in range(a.rounds):
            prompt = (f"Round {rnd}. Summarise the following in one sentence, then state the "
                      f"token count of the input.\n\n{filler}" if rnd % 2 else
                      f"Round {rnd}. Write a 6-line Python function that merges overlapping "
                      f"intervals and returns the count of merged intervals.")
            threads = [threading.Thread(target=lambda p=port: results.append(
                one_request(p, prompt, a.max_tokens))) for port in ports]
            for t in threads: t.start()
            for t in threads: t.join()
            samples.append(snapshot(ports, upstreams))
        receipt["requests"] = results
        receipt["during"] = samples
        receipt["post"] = snapshot(ports, upstreams)
        receipt["health_post"] = {str(p): health(p) for p in ports}

        ok = [r for r in results if r["ok"]]
        vram_max = max((g["used_mib"] for s in samples for g in s["gpus"]), default=0)
        avail_min = min((s["mem_available_gib"] for s in samples), default=0)
        psi_max = max((s["psi"]["full"] for s in samples), default=0)
        swap_growth = max((s["swap_used_gib"] for s in samples), default=0) - pre["swap_used_gib"]
        pss_max = max((l.get("pss_gib", 0) for s in samples for l in s["lanes"].values()), default=0)

        checks = {
            "all_requests_ok": len(ok) == len(results),
            "vram_within_bound": vram_max <= THRESHOLDS["vram_mib_per_lane"],
            "mem_available": avail_min >= THRESHOLDS["mem_available_gib_min"],
            "psi_full": psi_max <= THRESHOLDS["psi_full_avg10_max"],
            "swap_growth": swap_growth <= THRESHOLDS["swap_growth_gib_max"],
            "lane_pss": pss_max <= THRESHOLDS["lane_pss_gib_max"],
            "both_lanes_healthy_after": all(v == 200 for v in receipt["health_post"].values()),
        }
        receipt["observed"] = {"vram_mib_max": vram_max, "mem_available_gib_min": avail_min,
                               "psi_full_max": psi_max, "swap_growth_gib": round(swap_growth, 2),
                               "lane_pss_gib_max": pss_max,
                               "requests_ok": f"{len(ok)}/{len(results)}"}
        receipt["checks"] = checks
        receipt["verdict"] = "PASS" if all(checks.values()) else "FAIL"

    os.makedirs(a.out_dir, exist_ok=True)
    path = os.path.join(a.out_dir, f"smoke-{a.label}-{time.strftime('%Y%m%dT%H%M%S')}.json")
    with open(path, "w") as f:
        json.dump(receipt, f, indent=1)
    print(json.dumps({k: receipt.get(k) for k in ("label", "mode", "verdict", "observed", "checks")}, indent=1))
    print("receipt:", path)


if __name__ == "__main__":
    main()
