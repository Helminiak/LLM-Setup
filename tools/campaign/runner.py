#!/usr/bin/env python3
"""Run one experiment arm against a lane, and refuse to run when that is not authorised.

Two execution modes, because the frozen baseline changes for two different reasons:

  mode "server"   the arm changes something only a restart can change — quantisation, engram
                  precision, context size, MTP depth, adapter. The runner launches its own
                  systemd user unit on the arm's GPU and port, waits for health, runs the suite,
                  and stops only the unit it created.
  mode "request"  the arm changes only per-request sampling — temperature, top-p/top-k, reasoning
                  effort, reasoning budget. No restart: arms are interleaved inside one server, in
                  a fixed seed order, which also removes restart noise from the comparison.

Refusals are deliberate and are checked before anything is launched:
  - a qualification lock is held, or the handover guard does not authorise lane work
  - the spec's GPU already has a foreign lane on it, or the port is taken
  - the spec's adapter does not resolve every target against the spec's model
  - the host does not have the memory headroom the spec declares

Usage:
    runner.py --spec specs/exp-02-effort-xhigh.json --dry-run
    runner.py --spec specs/exp-03-kvlink-scale-1.0.json
    runner.py --suite suites/eng-core.jsonl --endpoint http://127.0.0.1:18999 --mode request ...
"""
import argparse
import json
import os
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from checkrun import (RefusedPath, UnresolvedPath, check_env, checks_argv,  # noqa: E402
                      expand, run_check)

# Everything host-specific is derived from this checkout and can be overridden, so a run from
# another clone reads that clone's suite and guard instead of this machine's paths.
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOCK = os.environ.get("CAMPAIGN_LOCK", "/home/joe/.local/state/qwenguard/qualification.lock")
GUARD = os.environ.get("CAMPAIGN_GUARD",
                       os.path.join(_ROOT, "configs", "baselines", "BASE-GSQ-001", "handover-guard.sh"))
STATE = os.environ.get("CAMPAIGN_STATE",
                       os.path.join(_ROOT, "results", "dual-gpu-ab-2026-12-07", "experiments"))
TOOLS = os.environ.get("CAMPAIGN_TOOLS",
                       os.path.join(_ROOT, "configs", "baselines", "BASE-GSQ-001", "tools"))
RUNS = os.environ.get("CAMPAIGN_RUNS",
                      os.path.join(os.environ.get("CAMPAIGN_WORKDIR") or "/tmp", "campaign", "runs"))


class Refused(Exception):
    pass


def http_json(url, payload=None, timeout=900):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"},
                                 method="GET" if data is None else "POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def file_sha256(path, use_cache=True):
    """Content hash, cached by (size, mtime, inode) so a 21 GB artifact is not rehashed every run.

    The sidecar is only trusted when it is ours, a regular file, and not group/world writable: a
    writable sidecar would let anything claim a digest without the bytes ever being read.
    """
    # use_cache=False must BYPASS the cache, not consult a second sidecar: a stale `.sha256.nocache`
    # left by an earlier recompute made the "fresh" path return cached bytes, so a genuine re-read
    # was never performed (found 2026-12-09 on the Q8 engram: two sidecars, one wrong digest).
    side = path + ".sha256" if use_cache else None
    st = os.stat(path)
    try:
        if side is None:
            raise FileNotFoundError("cache bypassed")
        sst = os.lstat(side)
        if (sst.st_uid == os.getuid() and stat.S_ISREG(sst.st_mode)
                and not (sst.st_mode & 0o022)):
            with open(side, "r", encoding="utf-8") as f:
                sz, mt, ino, digest = f.read().split()
            if (int(sz) == st.st_size and int(mt) == int(st.st_mtime)
                    and int(ino) == st.st_ino):
                return digest
    except Exception:
        pass
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    digest = h.hexdigest()
    try:
        if side is None:
            return digest
        fd = os.open(side, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(f"{st.st_size} {int(st.st_mtime)} {st.st_ino} {digest}\n")
    except OSError:
        pass
    return digest


def preflight(spec, allow_locked=False):
    """Everything that can make a run invalid, checked before a lane is touched."""
    if os.path.exists(LOCK) and not allow_locked:
        raise Refused(f"qualification lock is held ({LOCK}); lane work is not authorised")
    if not os.path.exists(GUARD):
        raise Refused(f"authority gate missing: {GUARD}")
    g = subprocess.run([GUARD, "check"], capture_output=True, text=True)
    if g.returncode != 0 and not allow_locked:
        raise Refused("handover guard refuses: " + g.stdout.strip().splitlines()[0])

    # declared artifact hashes first: a right-sized file with wrong content invalidates everything
    # downstream, and that failure has already happened once on this host
    arts = spec.get("artifacts") or {}
    missing_keys = [k for k in ("model", "ple", "mmproj") if k not in arts]
    if missing_keys:
        raise Refused(f"spec declares no hash for {missing_keys}; an unchecked artifact is not "
                      f"an admitted artifact")
    for key, want in arts.items():
        if not isinstance(want, str) or len(want) < 16:
            raise Refused(f"declared hash for {key} is too short to be an identity "
                          f"({want!r}); refusing rather than matching everything")
        path = spec.get({"model": "model", "ple": "ple", "mmproj": "mmproj"}.get(key, key))
        actual = file_sha256(path)
        if not actual.startswith(want) and actual != want:
            # the cache is a fast path, never an authority: a stale or corrupt sidecar must not
            # refuse a run, so re-read the file before making the claim
            fresh = file_sha256(path, use_cache=False)
            if not fresh.startswith(want) and fresh != want:
                os.remove(path + ".sha256") if os.path.exists(path + ".sha256") else None
                raise Refused(f"artifact {key} hash {fresh[:16]}… does not match declared "
                              f"{want[:16]}… ({os.path.basename(path)}) [recomputed]")
            print(f"note: cached hash for {key} was stale ({actual[:16]}…), recomputed "
                  f"{fresh[:16]}… which matches")
            actual = fresh

    if spec["mode"] == "server":
        port = spec["port"]
        r = subprocess.run(["ss", "-lnt"], capture_output=True, text=True).stdout
        if f":{port} " in r or f":{port}\n" in r:
            raise Refused(f"port {port} is already bound")
        gpu = str(spec["gpu"])
        smi = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=gpu_uuid,pid,used_memory", "--format=csv,noheader"],
            capture_output=True, text=True).stdout
        idx = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,uuid", "--format=csv,noheader"],
            capture_output=True, text=True).stdout
        uuid = next((l.split(", ")[1] for l in idx.splitlines()
                     if l.split(", ")[0] == gpu), None)
        busy = [l for l in smi.splitlines() if uuid and uuid in l]
        if busy and not spec.get("allow_shared_gpu"):
            raise Refused(f"GPU {gpu} already has {len(busy)} compute process(es): {busy}")

    adapter = spec.get("adapter")
    if adapter and not adapter.get("skip_target_check"):
        chk = subprocess.run([sys.executable, os.path.join(TOOLS, "lora_check.py"),
                              "--adapter", adapter["path"], "--model", spec["model"]],
                             capture_output=True, text=True)
        if chk.returncode != 0:
            raise Refused("adapter targets do not resolve: " + chk.stdout.strip().splitlines()[-1])


def argv_for(spec):
    a = [
        spec["binary"], "-m", spec["model"],
        "--ple", spec["ple"], "--mmproj", spec["mmproj"],
        "--alias", spec["alias"],
        "--host", "127.0.0.1", "--port", str(spec["port"]),
        "-ngl", "999", "--device", "CUDA0", "--split-mode", "none",
        "--ctx-size", str(spec["ctx"]),
        "--cache-type-k", spec.get("cache_k", "f16"), "--cache-type-v", spec.get("cache_v", "f16"),
        "--flash-attn", "on", "--parallel", "1",
        "--batch-size", str(spec.get("batch", 2048)), "--ubatch-size", str(spec.get("ubatch", 512)),
        "--load-mode", "mmap", "--lazy-mode", "on",
        "--fit", "off", "--no-context-shift", "--jinja",
        "--reasoning-effort", spec.get("reasoning_effort", "xhigh"),
        "--temp", "1.0", "--top-p", "0.95", "--top-k", "20", "--min-p", "0.0",
        "--repeat-penalty", "1.0", "--repeat-last-n", "64",
        "--image-min-tokens", "1024",
    ]
    # default and use must agree: reading .get() in the guard and subscripting in the body is a
    # KeyError for any spec that omits the key, which is how this was found
    n_max = int(spec.get("spec_draft_n_max", 2))
    if n_max > 0:
        a += ["--spec-type", "draft-mtp", "--spec-draft-n-max", str(n_max)]
    if spec.get("adapter"):
        # exactly one of the two forms. Emitting both applied the adapter twice, and
        # --lora-scaled takes FNAME:SCALE as a single argument, not a separate scale token —
        # the s0.5 arm died on "lora-scaled format: FNAME:SCALE" before loading anything.
        scale = spec["adapter"].get("scale")
        if scale is None or float(scale) == 1.0:
            a += ["--lora", spec["adapter"]["path"]]
        else:
            a += ["--lora-scaled", f"{spec['adapter']['path']}:{scale}"]
    return a


def start_lane(spec):
    unit = f"exp-{spec['id']}-{spec['port']}"
    # a previous attempt leaves a transient unit behind, and systemd-run then fails with the
    # server's argv rather than anything useful. Clear it first, and report the real error.
    subprocess.run(["systemctl", "--user", "stop", unit], capture_output=True)
    subprocess.run(["systemctl", "--user", "reset-failed", unit], capture_output=True)
    cmd = ["systemd-run", "--user", f"--unit={unit}",
           "-p", f"MemoryMax={spec.get('memory_max', '16G')}",
           "-p", f"MemorySwapMax={spec.get('memory_max', '16G')}",
           "-E", f"CUDA_VISIBLE_DEVICES={spec['gpu']}"] + argv_for(spec)
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise Refused(f"could not start lane {unit}: {(p.stderr or p.stdout).strip()[:300]}")
    return unit


def wait_health(port, timeout=900):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=4) as r:
                if r.status == 200:
                    return time.time() - t0
        except Exception:
            pass
        time.sleep(3)
    raise Refused(f"lane on :{port} did not become healthy in {timeout}s")


def stop_lane(unit, port=None):
    """Stop and VERIFY. A stop that leaves the process holding VRAM is a leak that looks like
    success; the earlier version never checked."""
    r = subprocess.run(["systemctl", "--user", "stop", unit], capture_output=True, text=True)
    pid = None
    for _ in range(30):
        st = subprocess.run(["systemctl", "--user", "is-active", unit],
                            capture_output=True, text=True).stdout.strip()
        if st in ("inactive", "failed"):
            break
        time.sleep(1)
    if port:
        out = subprocess.run(["ss", "-lntp"], capture_output=True, text=True).stdout
        for line in out.splitlines():
            if f":{port} " in line and "pid=" in line:
                pid = int(line.split("pid=")[1].split(",")[0])
    if pid:
        # only the listener this run created, identified by the port it was given
        subprocess.run(["kill", "-TERM", str(pid)], capture_output=True)
        time.sleep(3)
        if os.path.exists(f"/proc/{pid}"):
            subprocess.run(["kill", "-KILL", str(pid)], capture_output=True)
        print(f"WARNING: {unit} left a listener on :{port} (pid {pid}); terminated it")
    return r.returncode


# Graders that verify a hidden suite, and the suite each one uses. The runner decides availability
# itself, before the grader runs: exit statuses and stdout are candidate-controlled because a grader
# imports the candidate, so neither can carry "infrastructure unavailable" (Codex review, third pass).
SUITE_REQUIREMENTS = {
    "eng05_grade.py": "results/dual-gpu-ab-2026-12-07/eng/ENG05/hidden/test_ledger_hidden.py",
    "eng06_grade.py": "results/dual-gpu-ab-2026-12-07/eng/ENG06/hidden/test_analyse_hidden.py",
    "real02_grade.py": "results/dual-gpu-ab-2026-12-07/eng/REAL02/hidden/test_flow42_validate_hidden.py",
    "real03_grade.py": "results/dual-gpu-ab-2026-12-07/eng/REAL03/hidden/test_flow42_parse_hidden.py",
    "real04_grade.py": "results/dual-gpu-ab-2026-12-07/eng/REAL04/hidden/test_registry_validate_hidden.py",
}


def _repo_root():
    # tools/campaign/runner.py -> tools/campaign -> tools -> <checkout>
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def suite_preflight(chk):
    """Is the suite this grader needs available? Decided here, before any candidate code exists.

    The grader is resolved from the check's own argv through checkrun (which expands ${VAR} and pins the
    file), so the mapping cannot be bypassed by quoting, by an environment variable, or by naming a
    grader in an argument. Unknown graders simply have no requirement.
    """
    try:
        argv, _ = checks_argv(chk, check_env())
    except Exception as e:                     # RefusedPath / UnresolvedPath: grading cannot start
        return False, str(e)
    name = os.path.basename(argv[2]) if len(argv) > 2 else ""
    suite_rel = SUITE_REQUIREMENTS.get(name)
    if suite_rel is None:
        return True, None
    import importlib.util
    hp_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks", "hidden_pin.py")
    spec = importlib.util.spec_from_file_location("_runner_hidden_pin", hp_path)
    hidden_pin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hidden_pin)
    suite = os.path.join(_repo_root(), suite_rel)
    try:
        ok, reason = hidden_pin.verify(suite)
    except Exception as e:
        return False, f"{name}: suite verification failed ({e})"
    if not ok:
        return False, f"{name} needs {suite_rel}: {reason}"
    return True, None


def _infra(tail):
    return {"check_rc": None, "check_tail": [tail], "accepted": None,
            "outcome": "infra_invalid", "grader_status": "unavailable"}


def grade(chk, text=None, workdir=None):
    """Grade one attempt, keeping four outcomes apart instead of two.

    accepted        the grader ran and passed
    rejected        the grader ran and failed the answer, or the candidate hit the grader's own
                    timeout: that is the model's result, however inconvenient
    infra_invalid   the grader could not run (missing/unpinned/mismatched file) or refused because
                    the hidden suite is not provisioned. The model is not charged for this, and the
                    attempt is dropped from every denominator.
    unchecked       no grader was declared for the task

    The distinction is not cosmetic: five arms in the 2026-12-09 campaign were invalidated because a
    fresh checkout has no hidden ENG05/ENG06 sources and every such attempt was recorded as a
    rejection.
    """
    ok, why = suite_preflight(chk)
    if not ok:
        return _infra(f"GRADER UNAVAILABLE: {why}")
    try:
        p, wd = run_check(chk, text=text, workdir=workdir)
    except (RefusedPath, UnresolvedPath) as e:
        return _infra(f"GRADER UNAVAILABLE: {e}")
    except subprocess.TimeoutExpired as e:
        # a candidate that never terminates is a candidate failure; calling it infrastructure would
        # hide a model that hangs (Codex review 2026-12-09, blocker 2)
        return {"check_rc": None, "check_tail": [f"CANDIDATE TIMEOUT after {e.timeout}s"],
                "accepted": False, "outcome": "rejected", "grader_status": "ran_timeout"}
    tail = (p.stdout + p.stderr).strip().splitlines()[-3:]
    return {"check_rc": p.returncode, "check_tail": tail,
            "accepted": p.returncode == 0,
            "outcome": "accepted" if p.returncode == 0 else "rejected",
            "grader_status": "verified",
            # where the graded text lives, so a disputed verdict can be re-graded from the record
            # instead of argued about. That re-read is how the shared-workdir defect was found.
            "workdir": wd}


def run_task(port, task, sampling, workdir=None):
    payload = {"model": sampling.get("model", "local"),
               "messages": [{"role": "user", "content": task["prompt"]}],
               "max_tokens": task.get("max_tokens", 2048),
               "temperature": sampling.get("temperature", 1.0),
               "top_p": sampling.get("top_p", 0.95),
               "top_k": sampling.get("top_k", 20),
               "min_p": sampling.get("min_p", 0.0),
               "seed": task.get("seed", 1234),
               "stream": False}
    for k in ("reasoning_effort", "reasoning_budget_tokens", "repetition_penalty"):
        if k in sampling:
            payload[k] = sampling[k]
    t0 = time.perf_counter()
    try:
        r = http_json(f"http://127.0.0.1:{port}/v1/chat/completions", payload)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")[:400]
        return {"id": task["id"], "ok": False, "error": f"HTTP {e.code}: {body}",
                "wall_ms": int((time.perf_counter() - t0) * 1000)}
    except (TimeoutError, OSError) as e:
        # a 16k-token generation can outlast a fixed client timeout. That is a lost measurement, not
        # a reason to tear the lane down and write no results at all, which is what used to happen.
        # URLError is handled by the HTTPError clause above only for HTTP status errors; other
        # URLError subclasses (connection refused, reset) land here.
        return {"id": task["id"], "ok": False, "error": f"request failed: {e}",
                "wall_ms": int((time.perf_counter() - t0) * 1000),
                "timed_out": "timed out" in str(e)}
    wall = (time.perf_counter() - t0) * 1000
    choice = (r.get("choices") or [{}])[0]
    usage = r.get("usage") or {}
    timings = r.get("timings") or {}
    msg = choice.get("message") or {}
    text = msg.get("content") or ""
    # this server reports reasoning as message.reasoning_content; usage carries no reasoning
    # breakdown. Record the raw size and a labelled estimate rather than a false zero.
    reasoning = msg.get("reasoning_content") or ""
    reasoning_tokens = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    if reasoning_tokens is None and reasoning:
        reasoning_tokens_est = max(1, round(len(reasoning) / 4))
    else:
        reasoning_tokens_est = reasoning_tokens
    out = {
        "id": task["id"],
        "wall_ms": int(wall),
        "ttft_ms": timings.get("prompt_ms"),
        "decode_tps": timings.get("predicted_per_second"),
        "prefill_tps": timings.get("prompt_per_second"),
        # draft accounting from the server's own timings: a speculation claim without these is
        # an inference about the engine, not a measurement of it (Claude design review 2026-12-09)
        "draft_n": timings.get("draft_n"),
        "draft_n_accepted": timings.get("draft_n_accepted"),
        "completion_tokens": usage.get("completion_tokens"),
        "reasoning_tokens": reasoning_tokens,
        "reasoning_tokens_est": reasoning_tokens_est,
        "reasoning_chars": len(reasoning),
        "finish_reason": choice.get("finish_reason"),
        "text_sha256": __import__("hashlib").sha256(text.encode()).hexdigest()[:16],
        "chars": len(text),
    }
    # truncation is a failure of the arm, not of the task: record it explicitly
    out["truncated"] = out["finish_reason"] == "length"
    chk = task.get("check")
    if chk and workdir:
        # isolate the grading directory per arm, task and repeat
        chk = dict(chk, workdir=workdir)
    if chk:
        out.update(grade(chk, text=text, workdir=workdir))
    else:
        # no executable acceptance: correctness is unproven, not assumed
        out["accepted"] = None
    out["ok"] = True
    return out


def summarise(rows, arm, elapsed_s=None):
    # Three populations, kept apart so a rate can never be computed over a mixture that includes a
    # row it does not describe (Codex review 2026-12-09):
    #   requests  everything attempted, including transport errors and infrastructure-invalid rows
    #   graded    requests that produced text and were graded by a grader that actually ran
    #   attempted graded and not truncated: the only denominator first_pass_rate uses
    transport = [r for r in rows if not r.get("ok")]
    ok_rows = [r for r in rows if r.get("ok")]
    infra = [r for r in ok_rows if r.get("outcome") == "infra_invalid"]
    unchecked = [r for r in ok_rows
                 if r.get("outcome") != "infra_invalid" and r.get("accepted") is None]
    done = [r for r in ok_rows
            if r.get("outcome") != "infra_invalid" and r.get("accepted") is not None]
    acc = [r for r in done if r.get("accepted")]
    lat = sorted(r["wall_ms"] for r in done) or [0]
    ct = [r.get("completion_tokens") or 0 for r in done]
    # prefer the server's own count; fall back to the labelled estimate
    rt = [(r.get("reasoning_tokens") if r.get("reasoning_tokens") is not None
           else (r.get("reasoning_tokens_est") or 0)) for r in done]
    # wall clock for the run, not just the sum of request times: grading and retries are part of
    # what an accepted task costs, and a fast stub would otherwise round the total to zero
    wall_s = elapsed_s if elapsed_s else sum(r["wall_ms"] for r in done) / 1000.0
    wall_s = max(wall_s, sum(r["wall_ms"] for r in done) / 1000.0, 1e-6)
    # a truncated request ran out of budget — that is a different outcome from a wrong answer, and
    # conflating them charges the model for the budget. Both are reported.
    decided = [r for r in done if not r.get("truncated")]
    decided_acc = [r for r in decided if r.get("accepted")]
    return {
        "arm": arm,
        "requests": len(rows),
        "decided_attempts": len(decided),
        "first_pass_of_decided": round(len(decided_acc) / len(decided), 4) if decided else None,
        "truncated_rate": round(len([r for r in done if r.get("truncated")]) / len(done), 4) if done else None,
        "errors": len(transport),
        "accepted": len(acc),
        "attempted_acceptance": len(decided),
        "first_pass_rate": round(len(decided_acc) / len(decided), 4) if decided else None,
        "accepted_per_hour": round(len(acc) / (wall_s / 3600.0), 2) if wall_s else None,
        "truncations": len([r for r in done if r.get("truncated")]),
        "median_wall_ms": lat[len(lat) // 2],
        "completion_tokens": sum(ct),
        "reasoning_tokens": sum(rt),
        "reasoning_per_accepted": round(sum(rt) / len(acc), 1) if acc else None,
        "tokens_per_accepted": round(sum(ct) / len(acc), 1) if acc else None,
        "infra_invalid": len(infra),
        "unchecked": len(unchecked),
        "infra_invalid_reasons": sorted({(r.get("check_tail") or ["?"])[0][:80] for r in infra}),
    }


def distinct_completions(rows):
    """Repetition check: identical outputs across seeds mean the sampler is not varying."""
    return len({r.get("text_sha256") for r in rows if r.get("ok")})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec")
    ap.add_argument("--suite")
    ap.add_argument("--endpoint")
    ap.add_argument("--mode", choices=("server", "request"))
    ap.add_argument("--repeats", type=int, default=None,
                    help="defaults to the spec's repeats: a run that ignores it is not the run "
                         "the spec describes")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--serve-only", action="store_true",
                    help="launch the lane, hold it, run nothing: for sweeps on one load")
    ap.add_argument("--sampling", help='JSON merged into the spec sampling, e.g. {"temperature":0.6}')
    ap.add_argument("--escalate", metavar="EFFORT",
                    help="retry a decided-rejected task once at this reasoning_effort, and charge "
                         "the total cost to the arm: tests escalate-on-failure routing")
    ap.add_argument("--allow-locked", action="store_true",
                    help="bypass the lock check (tests only; never for a real arm)")
    a = ap.parse_args()
    if not a.spec:
        raise SystemExit("--spec is required")
    spec = json.load(open(a.spec))
    if a.sampling:
        override = json.loads(a.sampling)
        spec["sampling"] = {**spec.get("sampling", {}), **override}
        # three sweeps against one lane would otherwise all be filed under the same arm name and
        # become indistinguishable in the comparison; put the treatment in the identity
        suffix = "-".join(f"{k.replace('_', '')[:6]}={v}" for k, v in sorted(override.items()))
        spec["id"] = f"{spec['id']}@{suffix}"
    mode = a.mode or spec["mode"]
    if a.repeats is None:
        a.repeats = int(spec.get("repeats", 1))
    spec["mode"] = mode

    pre = None
    try:
        preflight(spec, allow_locked=a.allow_locked)
        pre = "PASS"
    except Refused as e:
        pre = f"REFUSE: {e}"

    if not pre or pre != "PASS":
        print(f"REFUSED: {pre}")
        return 1
    suite_path = a.suite or expand(spec["suite"], check_env())
    tasks = [json.loads(l) for l in open(suite_path) if l.strip()]
    if len({t["id"] for t in tasks}) != len(tasks):
        raise SystemExit("duplicate task ids in suite")
    print(f"arm {spec['id']}  mode {mode}  tasks {len(tasks)}  repeats {a.repeats}")

    if a.dry_run:
        print(f"preflight: {pre}")
        if mode == "server":
            print("would launch:", " ".join(argv_for(spec)))
        print("nothing launched (dry run)")
        return 0 if pre == "PASS" or a.allow_locked else 1

    unit, endpoint = None, a.endpoint
    if mode == "server":
        if not endpoint:
            unit = start_lane(spec)
            t = wait_health(spec["port"])
            print(f"lane healthy on :{spec['port']} after {t:.0f}s (unit {unit})")
            endpoint = f"http://127.0.0.1:{spec['port']}"
            if a.serve_only:
                # hold the lane so a sweep of sampling arms can run against one load. Reloading a
                # 41 GB engram per sampling variant would cost more than the measurements.
                print(f"serving only; unit {unit} on :{spec['port']} "
                      f"(stop with: systemctl --user stop {unit})")
                try:
                    while True:
                        time.sleep(30)
                except KeyboardInterrupt:
                    pass
                finally:
                    stop_lane(unit)
                return 0
    elif not endpoint:
        raise SystemExit("request mode needs --endpoint")

    props = http_json(f"{endpoint}/props")
    n_ctx = props.get("default_generation_settings", {}).get("n_ctx")
    print(f"serving n_ctx={n_ctx} alias={props.get('model_alias')}")

    rows = []
    port_now = spec["port"] if mode == "server" else int(endpoint.rsplit(':', 1)[1])
    t_run = time.perf_counter()
    try:
        for rep in range(a.repeats):
            for task in tasks:
                wd = os.path.join(RUNS, spec["id"], task["id"], f"rep{rep}")
                r = run_task(spec["port"] if mode == "server" else int(endpoint.rsplit(':', 1)[1]),
                             {**task, "seed": task.get("seed", 1234) + rep},
                             spec.get("sampling", {}), workdir=wd)
                # escalate-on-failure: a cheap first attempt, a stronger retry only where the
                # first failed. Cost is charged in full, so the throughput number stays honest.
                if (a.escalate and r.get("ok") and r.get("accepted") is False
                        and not r.get("truncated") and r.get("outcome") != "infra_invalid"):
                    r2 = run_task(port_now, {**task, "seed": task.get("seed", 1234) + rep},
                                  {**spec.get("sampling", {}), "reasoning_effort": a.escalate},
                                  workdir=wd + f"-esc{a.escalate}")
                    r["escalated"] = True
                    r["first_attempt"] = {k: r.get(k) for k in
                                          ("accepted", "completion_tokens", "reasoning_tokens", "wall_ms")}
                    r["escalation"] = {k: r2.get(k) for k in
                                       ("accepted", "completion_tokens", "reasoning_tokens", "wall_ms")}
                    r["accepted_via"] = "escalated" if r2.get("accepted") else "failed_both"
                    for k in ("completion_tokens", "reasoning_tokens", "reasoning_tokens_est", "wall_ms"):
                        r[k] = (r.get(k) or 0) + (r2.get(k) or 0)
                    if r2.get("outcome") == "infra_invalid":
                        # the retry could not be graded either: the attempt's status is unknown, not
                        # "failed both" (it used to become accepted=False here)
                        r.update({"accepted": None, "outcome": "infra_invalid",
                                  "grader_status": "unavailable", "accepted_via": "infra_invalid"})
                    else:
                        r["accepted"] = bool(r2.get("accepted"))
                        r["outcome"] = "accepted" if r["accepted"] else "rejected"
                    if not r["accepted"]:
                        r["check_tail"] = r2.get("check_tail") or r.get("check_tail")
                r["repeat"] = rep
                rows.append(r)
                mark = {True: "accepted", False: "rejected", None: "unchecked"}[r.get("accepted")] \
                    if r.get("ok") else "ERROR"
                print(f"  {task['id']:<16} rep{rep} {r.get('wall_ms', 0):>7} ms  "
                      f"ct={r.get('completion_tokens')}  {mark}")
    finally:
        if unit:
            stop_lane(unit, spec["port"])

    out = {
        "spec": spec, "mode": mode, "repeats": a.repeats,
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "summary": summarise(rows, spec["id"], time.perf_counter() - t_run),
        "distinct_outputs": distinct_completions(rows),
        "rows": rows,
    }
    os.makedirs(STATE, exist_ok=True)
    path = os.path.join(STATE, f"{spec['id']}-{time.strftime('%Y%m%dT%H%M%S')}.json")
    json.dump(out, open(path, "w"), indent=1)
    print(json.dumps(out["summary"], indent=1))
    print(f"written {path}")
    return 0 if out["summary"]["errors"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
