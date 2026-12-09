#!/usr/bin/env python3
"""Four-hour frozen endurance qualification: both lanes concurrent, under sustained load, with a verdict.

Design constraints, after independent review (Codex, 2026-12-09, findings P1-1/P2-7):

  * A lane that dies must not leave a clean-looking run. Every worker thread is wrapped, its death is
    recorded, and the run's verdict becomes INVALID — telemetry alone proving "the host was up" is
    not endurance evidence.
  * A service restarted underneath the run is a restart, not continuity: the lane PID is sampled and
    any change invalidates the interval.
  * The declared window starts when both lanes are actually serving, not when the script starts.
  * Coverage is required, not hoped for: too few graded attempts is INCOMPLETE, not a smaller sample.
  * Sustained load, not only sparse probes: configurable concurrent load workers per lane keep real
    generation in flight, so stability is measured under load as the directive asks.

Per lane: load workers (continuous fixed-length requests), a drift probe every probe_interval_s, one
graded engineering task every grade_interval_s, memory/P SI/swap/GPU/disk telemetry every
sample_interval_s. Receipts are appended and fsynced; progress.json is rewritten each sample.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

# derived, not hard-coded: these scripts live in <repo>/tools/campaign/, so the repo root is two
# levels up. CAMPAIGN_ROOT overrides it for an out-of-tree run.
ROOT = os.environ.get("CAMPAIGN_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "campaign"))
from checkrun import check_env, run_check  # noqa: E402
import runner  # noqa: E402


def post(base, payload, timeout=3600):
    req = urllib.request.Request(base + "/v1/chat/completions",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read()), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read()[:200]!r}"
    except Exception as e:
        return None, repr(e)[:200]


def parse_kv(path, key):
    try:
        m = re.search(rf"^{key}:\s+(\d+)", open(path).read(), re.M)
        return int(m.group(1)) if m else None
    except OSError:
        return None


def gpu_stats():
    out = subprocess.run(["nvidia-smi", "--query-gpu=index,utilization.gpu,memory.used,power.draw,"
                          "temperature.gpu", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True).stdout
    rows = []
    for line in out.strip().splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) == 5:
            try:
                rows.append({"gpu": p[0], "util_pct": float(p[1]), "mem_mib": float(p[2]),
                             "power_w": float(p[3]), "temp_c": float(p[4])})
            except ValueError:
                pass
    return rows


def disk_stats(dev):
    try:
        for line in open("/proc/diskstats"):
            p = line.split()
            if len(p) > 13 and p[2] == dev:
                return {"read_sectors": int(p[5]), "write_sectors": int(p[9])}
    except OSError:
        pass
    return None


def host_stats(pid):
    d = {}
    if pid and os.path.exists(f"/proc/{pid}/status"):
        for k in ("VmRSS", "VmSwap", "VmHWM"):
            d[k.lower() + "_kb"] = parse_kv(f"/proc/{pid}/status", k)
        d["pss_kb"] = parse_kv(f"/proc/{pid}/smaps_rollup", "Pss")
    d["mem_available_kb"] = parse_kv("/proc/meminfo", "MemAvailable")
    d["swap_free_kb"] = parse_kv("/proc/meminfo", "SwapFree")
    for kind in ("memory", "io"):
        try:
            d[f"psi_{kind}"] = open(f"/proc/pressure/{kind}").read().strip().replace("\n", " | ")
        except OSError:
            pass
    try:
        vm = open("/proc/vmstat").read()
        for k in ("pswpin", "pswpout", "pgmajfault"):
            m = re.search(rf"^{k}\s+(\d+)$", vm, re.M)
            d[k] = int(m.group(1)) if m else None
    except OSError:
        pass
    return d


def lane_pid(port):
    out = subprocess.run(["ss", "-lntp"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if f":{port} " in line and "pid=" in line:
            return int(line.split("pid=")[1].split(",")[0])
    return None


class Recorder:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()

    def write(self, obj):
        with self.lock:
            with open(self.path, "a") as f:
                f.write(json.dumps(obj, separators=(",", ":")) + "\n")
                f.flush()
                os.fsync(f.fileno())


def guarded(name, rec, counters, fn, finished, key):
    """Run a worker body; a death is recorded as a defect, never as silence."""
    try:
        fn()
        finished[key] = time.time()   # returned normally at the deadline
    except Exception as e:  # noqa: BLE001 - a worker crash must be visible
        counters[name]["errors"] += 1
        counters[name]["fatal"] = repr(e)[:300]
        rec.write({"kind": "lane_error", "ts": time.time(), "lane": name, "error": repr(e)[:300]})
        raise


def lane_worker(name, lane, man, rec, suite, stop, deadline, counters, workdir_root):
    base = lane["endpoint"]
    next_probe = time.time()
    next_grade = time.time() + 30
    idx = 0
    while not stop.is_set() and time.time() < deadline:
        now = time.time()
        if now >= next_probe:
            payload = {"model": lane.get("model", "local"),
                       "messages": [{"role": "user", "content": man["probe_prompt"]}],
                       "max_tokens": man.get("probe_tokens", 256),
                       "temperature": 0.0, "top_p": 1.0, "top_k": 1, "stream": False}
            if lane.get("reasoning_effort"):
                payload["reasoning_effort"] = lane["reasoning_effort"]
            t0 = time.perf_counter()
            d, err = post(base, payload)
            wall = time.perf_counter() - t0
            tim = (d or {}).get("timings") or {}
            counters[name]["probes"] += 1
            if err:
                counters[name]["errors"] += 1
            rec.write({"kind": "probe", "ts": now, "lane": name, "n": counters[name]["probes"],
                       "wall_s": round(wall, 3), "error": err,
                       "completion_tokens": ((d or {}).get("usage") or {}).get("completion_tokens"),
                       "decode_tps": tim.get("predicted_per_second"),
                       "draft_n": tim.get("draft_n"),
                       "draft_n_accepted": tim.get("draft_n_accepted")})
            next_probe = now + man["probe_interval_s"]
        if time.time() >= next_grade and time.time() < deadline:
            task = suite[idx % len(suite)]
            idx += 1
            counters[name]["graded"] += 1
            payload = {"model": lane.get("model", "local"),
                       "messages": [{"role": "user", "content": task["prompt"]}],
                       "max_tokens": lane.get("budget") or task.get("max_tokens", 16384),
                       "temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0,
                       "seed": 1234 + idx, "stream": False}
            if lane.get("reasoning_effort"):
                payload["reasoning_effort"] = lane["reasoning_effort"]
            t0 = time.perf_counter()
            d, err = post(base, payload)
            wall = time.perf_counter() - t0
            accepted, tail, wd = None, None, None
            check_error = None
            if d and task.get("check"):
                text = ((d.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                wd = os.path.join(workdir_root, f"{name}-{idx}-{int(time.time())}", task["id"])
                try:
                    p, wd = run_check(dict(task["check"], workdir=wd), text=text, workdir=wd)
                    accepted = p.returncode == 0
                    tail = (p.stdout + p.stderr).strip().splitlines()[-2:]
                except Exception as e:  # a grader fault is not a model verdict
                    check_error = repr(e)[:200]
                    counters[name]["grader_errors"] += 1
            usage = (d or {}).get("usage") or {}
            if err:
                counters[name]["errors"] += 1
            if accepted:
                counters[name]["accepted"] += 1
            rec.write({"kind": "req", "ts": time.time(), "lane": name, "workload": task["id"],
                       "n": counters[name]["graded"], "ok": d is not None, "error": err,
                       "grader_error": check_error, "wall_s": round(wall, 3),
                       "completion_tokens": usage.get("completion_tokens"),
                       "finish": ((d or {}).get("choices") or [{}])[0].get("finish_reason"),
                       "accepted": accepted, "check_tail": tail, "workdir": wd})
            next_grade = time.time() + man["grade_interval_s"]
        time.sleep(1)


def load_worker(name, lane, man, rec, stop, deadline, counters):
    """Keep real generation in flight so stability is measured under load, not at idle."""
    base = lane["endpoint"]
    prompt = man.get("load_prompt") or man["probe_prompt"]
    while not stop.is_set() and time.time() < deadline:
        payload = {"model": lane.get("model", "local"),
                   "messages": [{"role": "user", "content": prompt}],
                   "max_tokens": man.get("load_tokens", 192),
                   "temperature": 0.7, "top_p": 0.95, "top_k": 20, "stream": False}
        if lane.get("reasoning_effort"):
            payload["reasoning_effort"] = lane["reasoning_effort"]
        t0 = time.perf_counter()
        d, err = post(base, payload)
        wall = time.perf_counter() - t0
        tim = (d or {}).get("timings") or {}
        counters[name]["load"] += 1
        if err:
            counters[name]["errors"] += 1
        rec.write({"kind": "load", "ts": time.time(), "lane": name, "wall_s": round(wall, 3),
                   "error": err, "completion_tokens": ((d or {}).get("usage") or {}).get("completion_tokens"),
                   "decode_tps": tim.get("predicted_per_second")})
        time.sleep(float(man.get("load_gap_s", 3.0)) if not err else 2.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--hours", type=float, default=4.0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--owner-directive", required=True)
    ap.add_argument("--no-start-gpu1-lane", action="store_true")
    a = ap.parse_args()
    man = json.load(open(a.manifest))
    os.makedirs(a.out, exist_ok=True)
    journal = os.path.join(a.out, "endurance.jsonl")
    rec = Recorder(journal)

    lanes = dict(man["lanes"])
    g1 = lanes.get("gpu1")
    unit = None
    if g1 and not a.no_start_gpu1_lane:
        spec = g1["spec"]
        spec["mode"] = "server"
        from bench_arm import preflight_owner_directed
        authority = preflight_owner_directed(spec, a.owner_directive)
        spec_sha = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
        rec.write({"kind": "preflight", "ts": time.time(), "authority": authority,
                   "gpu1_spec_sha256": spec_sha})
        unit = runner.start_lane(spec)
        t = runner.wait_health(spec["port"])
        g1["endpoint"] = f"http://127.0.0.1:{spec['port']}"
        rec.write({"kind": "lane_up", "ts": time.time(), "lane": "gpu1", "unit": unit,
                   "load_s": round(t, 1), "gpu1_spec_sha256": spec_sha})

    suite = [json.loads(l) for l in open(os.path.join(ROOT, man["suite"])) if l.strip()]
    check_env()
    counters = {n: {"probes": 0, "graded": 0, "accepted": 0, "errors": 0, "load": 0,
                    "grader_errors": 0} for n in lanes}
    workdir_root = os.path.join(man.get("workdir_root") or
                               os.path.join(os.path.dirname(runner.RUNS), "endurance"), "runs")
    dev = os.path.basename(os.popen("findmnt -no SOURCE /").read().strip()).replace("/dev/", "")

    # the declared window starts now: both lanes are serving
    started = time.time()
    deadline = started + a.hours * 3600
    rec.write({"kind": "start", "ts": started, "manifest": man,
               "manifest_sha256": hashlib.sha256(open(a.manifest, "rb").read()).hexdigest(),
               "hours": a.hours, "owner_directive": a.owner_directive})

    stop = threading.Event()
    threads, finished = {}, {}
    for n, l in lanes.items():
        key = f"lane:{n}"
        th = threading.Thread(target=guarded, daemon=True,
                              args=(n, rec, counters,
                                    (lambda n=n, l=l: lane_worker(n, l, man, rec, suite, stop,
                                                                  deadline, counters, workdir_root)),
                                    finished, key))
        th.start()
        threads[key] = th
        for i in range(int(man.get("load_workers", 1))):
            key = f"load:{n}:{i}"
            lw = threading.Thread(target=guarded, daemon=True,
                                  args=(n, rec, counters,
                                        (lambda n=n, l=l: load_worker(n, l, man, rec, stop,
                                                                      deadline, counters)),
                                        finished, key))
            lw.start()
            threads[key] = lw

    pids = {n: lane_pid(int(l["endpoint"].rsplit(":", 1)[1])) for n, l in lanes.items()}
    rec.write({"kind": "pids", "ts": time.time(), "pids": pids})
    pid_changes = []
    next_sample = time.time()
    while time.time() < deadline:
        if time.time() >= next_sample:
            cur = {n: lane_pid(int(l["endpoint"].rsplit(":", 1)[1])) for n, l in lanes.items()}
            for n, p in cur.items():
                if pids.get(n) and p and p != pids[n]:
                    pid_changes.append({"lane": n, "from": pids[n], "to": p, "ts": time.time()})
                    rec.write({"kind": "pid_changed", "ts": time.time(), "lane": n,
                               "from": pids[n], "to": p})
                    pids[n] = p
            rec.write({"kind": "telemetry", "ts": time.time(), "gpu": gpu_stats(),
                       "host": {n: host_stats(p) for n, p in cur.items()},
                       "pids": cur, "disk": disk_stats(dev), "counters": dict(counters)})
            json.dump({"started": started, "elapsed_h": round((time.time() - started) / 3600, 3),
                       "deadline": deadline, "counters": counters,
                       # only threads that are NOT alive and did not return normally are a defect;
                       # a running thread is simply still working
                       "dead_early": [k for k, t in threads.items()
                                      if not t.is_alive() and k not in finished],
                       "pid_changes": pid_changes, "journal": journal},
                      open(os.path.join(a.out, "progress.json"), "w"), indent=1)
            next_sample = time.time() + man["sample_interval_s"]
        time.sleep(2)
    stop.set()
    for th in threads.values():
        th.join(timeout=300)

    dead = [k for k in threads if k not in finished]
    rec.write({"kind": "end", "ts": time.time(), "counters": counters,
               "dead_threads": dead, "pid_changes": pid_changes})
    if unit:
        runner.stop_lane(unit, int(g1["spec"]["port"]))
        rec.write({"kind": "lane_stopped", "ts": time.time(), "unit": unit})

    rows, probes_rows, tele, loads = [], [], [], []
    for line in open(journal):
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("kind") == "req":
            rows.append(o)
        elif o.get("kind") == "probe":
            probes_rows.append(o)
        elif o.get("kind") == "telemetry":
            tele.append(o)
        elif o.get("kind") == "load":
            loads.append(o)

    def pct(vals, q):
        vals = sorted(v for v in vals if v is not None)
        return vals[min(len(vals) - 1, int(round(q * (len(vals) - 1))))] if vals else None

    def draft(n):
        dn = sum(r.get("draft_n") or 0 for r in probes_rows if r["lane"] == n)
        da = sum(r.get("draft_n_accepted") or 0 for r in probes_rows if r["lane"] == n)
        return round(da / dn, 4) if dn else None

    graded = [r for r in rows if r.get("accepted") is not None]
    truncated = [r for r in rows if r.get("finish") == "length"]
    expected = max(1, int((a.hours * 3600) / man["grade_interval_s"])) * len(lanes)
    coverage = round(min(1.0, len(graded) / expected), 4) if expected else None
    reasons = []
    if dead:
        reasons.append(f"worker threads died: {dead}")
    if pid_changes:
        reasons.append(f"lane restarted during the interval: {pid_changes}")
    if [r for r in rows if r.get("grader_error")]:
        reasons.append(f"{len([r for r in rows if r.get('grader_error')])} grading faults")
    if coverage is not None and coverage < float(man.get("min_coverage_fraction", 0.6)):
        reasons.append(f"coverage {coverage} below {man.get('min_coverage_fraction', 0.6)}")
    if [r for r in rows if not r.get("ok")] and len([r for r in rows if not r.get("ok")]) > max(
            3, 0.05 * max(1, len(rows))):
        reasons.append(f"{len([r for r in rows if not r.get('ok')])} transport failures")
    verdict = "ACCEPTED" if not reasons else ("INCOMPLETE" if not dead and not pid_changes else "INVALID")

    summary = {
        "verdict": verdict, "problems": reasons,
        "hours_declared": a.hours, "elapsed_h": round((time.time() - started) / 3600, 3),
        "graded_attempts": len(rows), "graded_accepted": sum(1 for r in graded if r.get("accepted")),
        "graded_decided": len(graded), "coverage_fraction": coverage,
        "accepted_rate": round(sum(1 for r in graded if r.get("accepted")) / len(graded), 4) if graded else None,
        "truncated_graded": len(truncated),
        "transport_failures": sum(1 for r in rows if not r.get("ok")),
        "per_lane": {n: {"graded": sum(1 for r in rows if r["lane"] == n),
                         "accepted": sum(1 for r in rows if r["lane"] == n and r.get("accepted")),
                         "p50_wall_s": pct([r["wall_s"] for r in rows if r["lane"] == n], 0.5),
                         "p95_wall_s": pct([r["wall_s"] for r in rows if r["lane"] == n], 0.95),
                         "per_task": {t: [sum(1 for r in rows if r["lane"] == n and r["workload"] == t),
                                          sum(1 for r in rows if r["lane"] == n and r["workload"] == t
                                              and r.get("accepted"))]
                                      for t in sorted({r["workload"] for r in rows if r["lane"] == n})},
                         "load_requests": sum(1 for r in loads if r["lane"] == n),
                         "load_p50_s": pct([r["wall_s"] for r in loads if r["lane"] == n], 0.5)}
                     for n in lanes},
        "probes": {n: {"n": sum(1 for r in probes_rows if r["lane"] == n),
                       "decode_tps_p50": pct([r.get("decode_tps") for r in probes_rows
                                              if r["lane"] == n], 0.5),
                       "decode_tps_min": min([r["decode_tps"] for r in probes_rows
                                              if r["lane"] == n and r.get("decode_tps")], default=None),
                       "decode_tps_first": next((r.get("decode_tps") for r in probes_rows
                                                 if r["lane"] == n), None),
                       "decode_tps_last": next((r.get("decode_tps") for r in reversed(probes_rows)
                                                if r["lane"] == n), None),
                       "draft_accept": draft(n)} for n in lanes},
        "resources": {
            "gpu_temp_max_c": max((g["temp_c"] for t in tele for g in t.get("gpu") or []), default=None),
            "gpu_power_max_w": max((g["power_w"] for t in tele for g in t.get("gpu") or []), default=None),
            "mem_available_min_kb": min((h.get("mem_available_kb") for t in tele
                                         for h in (t.get("host") or {}).values()
                                         if h.get("mem_available_kb")), default=None),
            "swap_free_min_kb": min((h.get("swap_free_kb") for t in tele
                                     for h in (t.get("host") or {}).values()
                                     if h.get("swap_free_kb")), default=None),
            "vram_max_mib": max((g["mem_mib"] for t in tele for g in t.get("gpu") or []), default=None),
            "disk_read_sectors": (tele[-1]["disk"]["read_sectors"] - tele[0]["disk"]["read_sectors"])
            if tele and tele[0].get("disk") and tele[-1].get("disk") else None,
            "telemetry_samples": len(tele)},
        "counters": counters, "dead_threads": dead, "pid_changes": pid_changes,
    }
    json.dump(summary, open(os.path.join(a.out, "summary.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
