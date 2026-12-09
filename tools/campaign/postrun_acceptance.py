#!/usr/bin/env python3
"""Post-run acceptance for the endurance interval — evidence, not assertion.

Produces the machine-checkable record the owner's directive substitutes for a supervisor signature:
the interval must actually have completed, the frozen configuration must still verify, the artifacts
must still hash to their frozen values, and the lanes' measured behaviour must be reported as
measured (including anything that failed).

Exit 0 only when every required element is present and true. A PARTIAL acceptance is written and
returns 2, so an incomplete interval cannot be mistaken for a finished one.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
import time
from collections import Counter

STATE = "/home/joe/.local/state/qwenguard"
JOURNAL = os.path.join(STATE, "endurance_final.jsonl")
LOCK = os.path.join(STATE, "qualification.lock")
OUTDIR = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/results"
BASE = "/home/joe/LLM-Setup/configs/baselines/BASE-GSQ-001"
ARTIFACTS = {
    "model": ("/home/joe/models/gsq-iq3/Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf",
              "8f6eca998b30c253"),
    "engram_bf16": ("/home/joe/models/gsq-iq3/ngram/Qwen4-35B-A3B-ngram-BF16.gguf", "7acac59cc1bc60d7"),
    "mmproj": ("/home/joe/models/gsq-iq3/mmproj-Qwen4-35B-A3B-BF16.gguf", "93d26db1c905ea7f"),
    "engine": ("/home/joe/.local/state/inference-research/qwen4-35b-a3b-20261204/build-sm120/bin/llama-server",
               None),
}


def sha256(path, cache=True):
    """Delegate to the runner's helper.

    This module and runner.py used to write the same sidecar path with different field counts
    (3 here, 4 there), so whichever ran last could leave a file the other could not parse — which is
    how a wrong digest ended up refusing a valid arm. One implementation, one format.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    from runner import file_sha256
    return file_sha256(path, use_cache=cache)


def _utc_timestamp(text):
    from datetime import datetime, timezone
    dt = datetime.fromisoformat(text)
    return dt.replace(tzinfo=timezone.utc).timestamp() if dt.tzinfo is None else dt.timestamp()


def interval(declared_override=None):
    """Declared window from the lock (or an explicit override), observed span from the journal."""
    declared = None
    if declared_override:
        declared = declared_override
    try:
        if declared is not None:
            raise OSError("declared window provided on the command line")

        txt = open(LOCK).read()
        # "qualification interval 2026-12-07T15:56 to 19:56"
        import re
        m = re.search(r"interval (\S+) to (\S+)", txt)
        if m:
            declared = (m.group(1), m.group(2))
    except OSError:
        # an explicit --declared must survive the "lock unavailable" path; the first version reset
        # it here, so the override silently became "no declared window"
        declared = declared_override if declared_override else None
    recs = []
    if os.path.exists(JOURNAL):
        for line in open(JOURNAL):
            line = line.strip()
            if not line:
                continue
            try:
                recs.append(json.loads(line))
            except Exception:
                continue
    reqs = [r for r in recs if r.get("kind") == "req"]
    # the interval's span is the span of the JOURNAL, not of the graded requests: grading runs every
    # grade_interval_s, so the last graded attempt is legitimately up to one interval before the end
    # and using it reported a completed 4 h interval as "journal stops before the declared end".
    ts = sorted(r["ts"] for r in recs if isinstance(r.get("ts"), (int, float)))
    failed = [r for r in reqs if not r.get("ok")]
    by_work = Counter(str(r.get("workload", "unknown")) for r in reqs)
    return {
        "declared": declared,
        "records": len(recs),
        "requests": len(reqs),
        "failures": len(failed),
        "failure_detail": [{"ts": r.get("ts"), "workload": r.get("workload")} for r in failed[:10]],
        "observed_start": ts[0] if ts else None,
        "observed_end": ts[-1] if ts else None,
        "observed_hours": round((ts[-1] - ts[0]) / 3600.0, 3) if len(ts) > 1 else None,
        "workloads": dict(by_work),
    }


def _pid_on(port):
    out = subprocess.run(["ss", "-lntp"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if f":{port} " in line and "pid=" in line:
            return int(line.split("pid=")[1].split(",")[0])
    return None


def lane_verification(port):
    """Port 18999 is the BASE-GSQ-001 locus and is verified against the frozen manifest.
    Port 18997 is the IQ4_XS/Q8 control lane — a different configuration by design, so asserting
    baseline equality against it would be a false failure. For that lane the evidence recorded is
    identity and stability (pid, argv digest, n_ctx), not equality with the baseline."""
    if port == 18999:
        r = subprocess.run([sys.executable, os.path.join(BASE, "verify.py"), str(port), "--rehash"],
                           capture_output=True, text=True, timeout=1800)
        tail = (r.stdout or r.stderr).strip().splitlines()
        verdict = next((l for l in reversed(tail) if l.startswith("RESULT")), "")
        return {"port": port, "role": "baseline_locus", "rc": r.returncode,
                "asserted_against": "BASE-GSQ-001", "verdict": verdict,
                "fails": [l for l in tail if " FAIL " in l][:8]}
    pid = _pid_on(port)
    ident = {}
    if pid:
        try:
            argv = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
            argv = [a.decode(errors="replace") for a in argv if a]
            ident = {
                "pid": pid,
                "argv_sha256": hashlib.sha256(b"\0".join(a.encode() for a in argv)).hexdigest(),
                "model": next((argv[i + 1] for i, a in enumerate(argv) if a == "-m"), None),
                "ctx": next((argv[i + 1] for i, a in enumerate(argv) if a in ("--ctx-size", "-c")), None),
            }
        except OSError as e:
            ident = {"pid": pid, "error": str(e)}
    try:
        props = json.loads(urllib.request.urlopen(
            f"http://127.0.0.1:{port}/props", timeout=8).read())
        ident["serving"] = True
        ident["n_ctx"] = props.get("default_generation_settings", {}).get("n_ctx")
        ident["alias"] = props.get("model_alias")
    except Exception as e:
        ident["serving"] = False
        ident["error"] = f"{type(e).__name__}"
    return {"port": port, "role": "control_lane", "rc": 0,
            "asserted_against": "its own recorded configuration",
            "verdict": "RECORDED (intentionally not BASE-GSQ-001)", "identity": ident,
            "fails": []}


def lane_role(port, role):
    """`released` lanes must not be serving; `standing` lanes must be, and report their identity."""
    pid = _pid_on(port)
    if role == "released":
        ok = pid is None
        return {"port": port, "role": "released", "rc": 0 if ok else 1,
                "asserted_against": "no process may be serving a released lane",
                "verdict": "RELEASED" if ok else f"STILL SERVING (pid {pid})",
                "fails": [] if ok else [f"pid {pid} still listening on :{port}"]}
    try:
        props = json.loads(urllib.request.urlopen(
            f"http://127.0.0.1:{port}/props", timeout=8).read())
        serving = True
        n_ctx = props.get("default_generation_settings", {}).get("n_ctx")
    except Exception:
        serving = False
        n_ctx = None
    ident = {"pid": pid, "serving": serving, "n_ctx": n_ctx}
    if pid:
        try:
            argv = [a.decode(errors="replace") for a in
                    open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0") if a]
            ident["argv_sha256"] = hashlib.sha256(b"\0".join(a.encode() for a in argv)).hexdigest()
            ident["model"] = next((argv[i + 1] for i, a in enumerate(argv) if a == "-m"), None)
        except OSError as e:
            ident["error"] = str(e)
    return {"port": port, "role": "standing", "rc": 0 if serving else 1,
            "asserted_against": "identity and availability of the standing lane",
            "verdict": "SERVING" if serving else "NOT SERVING", "identity": ident, "fails": []}


def main():
    global JOURNAL, ARTIFACTS, BASE, OUTDIR
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--journal", help="endurance journal to accept (default: the 2026-12-07 path)")
    ap.add_argument("--declared", help='declared window, e.g. "2026-12-09T10:05 to 2026-12-09T14:05"')
    ap.add_argument("--model-sha", help="expected sha256 prefix of the model actually served")
    ap.add_argument("--model-path", help="model file the lane served")
    ap.add_argument("--baseline-dir", help="baseline directory for manifest+verify (default BASE-GSQ-001)")
    ap.add_argument("--outdir", help="where to write POSTRUN-ACCEPTANCE-*.json")
    ap.add_argument("--lane-ports", default=None,
                    help='comma list port:role, role in {standing,released}, e.g. '
                         '"19297:standing,18999:released"; overrides the default 18997/18999 pairing')
    a = ap.parse_args()
    if a.journal:
        JOURNAL = a.journal
    if a.baseline_dir:
        BASE = a.baseline_dir
    if a.outdir:
        OUTDIR = a.outdir
    if a.model_sha or a.model_path:
        path, _ = ARTIFACTS["model"]
        ARTIFACTS["model"] = (a.model_path or path, a.model_sha or None)
    declared = None
    if a.declared:
        start, end = [x.strip() for x in a.declared.split(" to ")]
        declared = (start, end[11:16] if len(end) > 10 else end)
    now = time.time()
    iv = interval(declared)
    arts = {}
    for k, (path, want) in ARTIFACTS.items():
        got = sha256(path)
        arts[k] = {"path": path, "sha256": got,
                   "expected_prefix": want,
                   "ok": (want is None or got.startswith(want))}
    manifest_sha = sha256(os.path.join(BASE, "manifest.json"), cache=False)
    if a.lane_ports:
        lanes = []
        for item in a.lane_ports.split(","):
            port, role = item.split(":")
            if role not in ("standing", "released"):
                raise SystemExit(f"unknown lane role {role!r}")
            lanes.append(lane_role(int(port), role))
    else:
        lanes = [lane_verification(18997), lane_verification(18999)]

    # ---- verdict ---------------------------------------------------------
    problems = []
    if not iv["declared"]:
        problems.append("no declared window in the lock file")
    if iv["declared"]:
        from datetime import datetime
        try:
            end_ts = _utc_timestamp(f"{iv['declared'][0][:10]}T{iv['declared'][1]}:00")
        except ValueError as e:
            problems.append(f"cannot parse the declared window {iv['declared']!r}: {e}")
            end_ts = None
        if now < end_ts:
            problems.append(f"declared end {iv['declared'][1]} is still {int((end_ts-now)/60)} min away")
        elif end_ts is not None and (not iv["observed_end"] or iv["observed_end"] < end_ts - 5):
            problems.append("journal stops before the declared end")
    if iv["requests"] == 0:
        problems.append("no requests in the journal")
    # the runner must be gone: a journal still being appended to is not a finished interval.
    # Match on the interpreter's own argv only — a shell whose command text mentions "endurance"
    # is not the writer, and treating it as one would block acceptance forever.
    alive = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == os.getpid():
            continue
        try:
            argv = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
        except OSError:
            continue
        argv = [a.decode(errors="replace") for a in argv if a]
        if not argv or "python" not in os.path.basename(argv[0]):
            continue
        if any(a.endswith(".py") and "endurance" in os.path.basename(a) for a in argv):
            alive.append(f"{pid} {' '.join(argv)[:120]}")
    if alive:
        problems.append(f"endurance runner still alive, journal may still be growing: {alive[:3]}")
    # coverage: the interval must actually span its declared window, not merely touch its end
    if iv["declared"] and iv["observed_start"]:
        from datetime import datetime
        start_ts = _utc_timestamp(f"{iv['declared'][0][:10]}T{iv['declared'][0][11:]}:00")
        if iv["observed_start"] > start_ts + 300:
            problems.append(f"journal starts {int((iv['observed_start']-start_ts)/60)} min "
                            f"after the declared start")
    # no long gap: a hole in the middle is not continuous measurement
    if os.path.exists(JOURNAL):
        ts = sorted(json.loads(l)["ts"] for l in open(JOURNAL)
                    if l.strip() and json.loads(l).get("kind") == "req"
                    and isinstance(json.loads(l).get("ts"), (int, float)))
        gaps = [(b - a) for a, b in zip(ts, ts[1:])]
        if gaps and max(gaps) > 900:
            problems.append(f"largest gap between requests is {int(max(gaps))} s")
    for k, a in arts.items():
        if not a["ok"]:
            problems.append(f"artifact {k} hash drifted from the frozen value")
    if any(l["rc"] not in (0, 2) for l in lanes):
        problems.append("a lane failed configuration verification")

    rec = {
        "record": "postrun_acceptance",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "interval": iv,
        "artifacts": arts,
        "baseline_manifest_sha256": manifest_sha,
        "lanes": lanes,
        "problems": problems,
        "verdict": "ACCEPTED" if not problems else "INCOMPLETE",
        "notes": [
            "lane verdict PARTIAL means artifact hashes were skipped, not that anything failed",
            "failures are reported as measured; the interval is not re-scored",
        ],
    }
    os.makedirs(OUTDIR, exist_ok=True)
    p = os.path.join(OUTDIR, f"POSTRUN-ACCEPTANCE-{time.strftime('%Y%m%dT%H%M%S')}.json")
    # 0600: this file is what authorises lane mutation, so the guard refuses group/world-writable
    # copies. Writing it 0664 and then failing the release was a self-inflicted deadlock.
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(rec, f, indent=1)
    print(json.dumps({k: rec[k] for k in ("verdict", "problems")}, indent=1))
    print(f"interval: {iv['requests']} requests, {iv['failures']} failures, "
          f"{iv['observed_hours']} h observed, declared {iv['declared']}")
    print(f"artifacts: " + ", ".join(f"{k}={'ok' if v['ok'] else 'DRIFTED'}" for k, v in arts.items()))
    for l in lanes:
        print(f"lane {l['port']}: rc={l['rc']} {l['verdict'][:70]}")
    print(f"written {p}")
    return 0 if not problems else 2


if __name__ == "__main__":
    sys.exit(main())
