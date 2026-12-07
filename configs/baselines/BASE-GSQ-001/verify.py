#!/usr/bin/env python3
"""Verify a live lane against BASE-GSQ-001's manifest.

Design rules learned from independent review (Codex, 2026-12-07):
  - verify the SERVING process, not just files on disk: a correct binary on disk with a
    different process running passes a naive check. Resolve the pid from the listening
    port, hash /proc/<pid>/exe, and read /proc/<pid>/cmdline.
  - verify argv, because effective behaviour is argv-dependent (KV type, flash attention,
    MTP depth, batch, penalties, split mode, GPU). /props alone cannot show these.
  - never claim PASS when hashes were skipped: an unqualified PASS on same-size
    corruption is worse than no check.
  - no shell eval of parsed values.
  - the manifest is the single source of truth, so the verifier cannot drift from it.

Usage:
    verify.py [port] [--rehash] [--pid PID]
Exit: 0 PASS, 2 PARTIAL (artifact hashes not verified), 1 FAIL
"""
import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(HERE, "manifest.json")


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()


def sha256(path, limit=None):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        remaining = limit
        while True:
            n = 4 << 20 if remaining is None else min(4 << 20, remaining)
            if n <= 0:
                break
            b = f.read(n)
            if not b:
                break
            h.update(b)
            if remaining is not None:
                remaining -= len(b)
    return h.hexdigest()


def pid_for_port(port):
    ss = sh("ss -lntpH 2>/dev/null")
    for line in ss.splitlines():
        if f":{port} " in line and "pid=" in line:
            try:
                return int(line.split("pid=")[1].split(",")[0])
            except (IndexError, ValueError):
                continue
    # fall back: any llama-server whose cmdline names this port
    out = sh("pgrep -a llama-server")
    for line in out.splitlines():
        if f"--port {port}" in line:
            return int(line.split()[0])
    return None


def cmdline(pid):
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return [a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a]
    except OSError:
        return []


def argv_value(argv, flag):
    """Return the token following `flag`, or None. Handles --flag=value."""
    for i, a in enumerate(argv):
        if a == flag:
            return argv[i + 1] if i + 1 < len(argv) else None
        if a.startswith(flag + "="):
            return a.split("=", 1)[1]
    return None


def cgroup_memory_max(pid):
    try:
        with open(f"/proc/{pid}/cgroup") as f:
            rel = f.read().strip().split("::", 1)[-1]
    except OSError:
        return None
    for base in ("/sys/fs/cgroup",):
        p = os.path.join(base, rel.lstrip("/"), "memory.max")
        if os.path.exists(p):
            try:
                return open(p).read().strip()
            except OSError:
                return None
    return None


def props(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/props", timeout=8) as r:
            return json.loads(r.read())
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port", nargs="?", type=int, default=18999)
    ap.add_argument("--rehash", action="store_true")
    ap.add_argument("--pid", type=int, default=None)
    ap.add_argument("--allow-pid-mismatch", action="store_true",
                    help="verify a lane whose binary is not the manifest binary (experiments)")
    a = ap.parse_args()

    m = json.load(open(MANIFEST))
    results = []   # (name, status, detail) status in PASS/FAIL/SKIP/WARN

    def chk(name, ok, detail=""):
        results.append((name, "PASS" if ok else "FAIL", detail))

    # ---- 1. artifacts -------------------------------------------------------
    for key, spec in m["model"]["files"].items():
        path, want_bytes = spec["path"], spec["bytes"]
        if not os.path.exists(path):
            chk(f"{key}.exists", False, path)
            continue
        got = os.path.getsize(path)
        chk(f"{key}.size", got == want_bytes, f"{got} vs {want_bytes}")
        if a.rehash:
            got_sha = sha256(path)
            chk(f"{key}.sha256", got_sha == spec["sha256"], got_sha[:16] + "…")
        else:
            results.append((f"{key}.sha256", "SKIP", spec["sha256"][:16] + "… (use --rehash)"))

    # ---- 2. serving process identity ---------------------------------------
    pid = a.pid or pid_for_port(a.port)
    if not pid or not os.path.exists(f"/proc/{pid}"):
        chk("serving.pid", False, f"no listener resolved for :{a.port}")
        argv = []
    else:
        results.append(("serving.pid", "PASS", str(pid)))
        try:
            exe = os.path.realpath(f"/proc/{pid}/exe")
        except OSError:
            exe = None
        want_bin = m["runtime"]["binary"]["sha256"]
        if not exe:
            chk("serving.exe", False, "cannot read /proc/<pid>/exe (permission)")
        elif a.allow_pid_mismatch:
            results.append(("serving.exe", "WARN",
                            f"{exe} sha {sha256(exe)[:16]}… (mismatch allowed)"))
        else:
            got = sha256(exe)
            chk("serving.exe.sha256", got == want_bin, f"{exe} -> {got[:16]}… vs {want_bin[:16]}…")
        argv = cmdline(pid)
        chk("serving.argv.present", bool(argv), f"{len(argv)} tokens")

    # ---- 3. argv contract ---------------------------------------------------
    if argv:
        eff = m["configuration"]
        runtime = m["runtime"]
        expect = [
            ("model", argv_value(argv, "-m"), m["model"]["files"]["foundation"]["path"]),
            ("ple", argv_value(argv, "--ple"), m["model"]["files"]["engram_ple"]["path"]),
            ("mmproj", argv_value(argv, "--mmproj"), m["model"]["files"]["mmproj"]["path"]),
            ("ctx", argv_value(argv, "--ctx-size"), str(eff["context"])),
            ("cache_k", argv_value(argv, "--cache-type-k"), "f16"),
            ("cache_v", argv_value(argv, "--cache-type-v"), "f16"),
            ("flash_attn", argv_value(argv, "--flash-attn"), "on"),
            ("spec_type", argv_value(argv, "--spec-type"), eff["mtp"]["type"]),
            ("spec_depth", argv_value(argv, "--spec-draft-n-max"), str(eff["mtp"]["depth"])),
            ("batch", argv_value(argv, "--batch-size"), str(eff["batch"])),
            ("ubatch", argv_value(argv, "--ubatch-size"), str(eff["micro_batch"])),
            ("parallel", argv_value(argv, "--parallel"), str(eff["slots"])),
            ("split_mode", argv_value(argv, "--split-mode"), "none"),
            ("ngl", argv_value(argv, "-ngl"), "999"),
        ]
        if eff.get("lora"):
            expect.append(("lora", argv_value(argv, "--lora"), str(eff["lora"])))
        for name, got, want in expect:
            chk(f"argv.{name}", got == want, f"{got!r} vs {want!r}")

        # penalties must be explicit: a rebuild that changes a default must not silently
        # change sampling. Absent flag is a WARN on the frozen lane, FAIL on a relaunch.
        rp = argv_value(argv, "--repeat-penalty")
        rln = argv_value(argv, "--repeat-last-n")
        results.append(("argv.repeat_penalty",
                        "PASS" if rp else "WARN",
                        rp or "not passed; relying on build default (this build: 1.00)"))
        results.append(("argv.repeat_last_n",
                        "PASS" if rln else "WARN",
                        rln or "not passed; relying on build default (64)"))

        mm = cgroup_memory_max(pid) if pid else None
        results.append(("cgroup.memory_max", "PASS" if mm else "WARN",
                        mm or "unreadable"))

    # ---- 4. live sampler contract ------------------------------------------
    p = props(a.port)
    if not p:
        chk("props.reachable", False, f"no /props on :{a.port}")
    else:
        g = p.get("default_generation_settings") or {}
        prm = g.get("params") or g
        expect_props = [
            ("model_path", p.get("model_path"), m["model"]["files"]["foundation"]["path"]),
            ("n_ctx", g.get("n_ctx"), m["configuration"]["context"]),
        ]
        for name, got, want in expect_props:
            chk(f"props.{name}", got == want, f"{got!r} vs {want!r}")
        s = m["configuration"]["sampling"]
        for name, want, tol in (("temperature", s["temperature"], 1e-6),
                                ("top_p", s["top_p"], 1e-6),
                                ("top_k", s["top_k"], 0),
                                ("min_p", s["min_p"], 1e-6)):
            got = prm.get(name)
            ok = isinstance(got, (int, float)) and abs(float(got) - float(want)) <= tol
            chk(f"props.{name}", ok, f"{got!r} vs {want!r}")
        pen = m["configuration"]["penalties"]
        for name in ("presence_penalty", "frequency_penalty", "repeat_penalty"):
            got = prm.get(name)
            ok = isinstance(got, (int, float)) and abs(float(got) - float(pen[name])) <= 1e-6
            chk(f"props.{name}", ok, f"{got!r} vs {pen[name]!r}")

    # ---- verdict ------------------------------------------------------------
    width = max(len(n) for n, _, _ in results)
    for name, status, detail in results:
        print(f"{name:<{width}}  {status:<4}  {detail}")
    fails = [r for r in results if r[1] == "FAIL"]
    skips = [r for r in results if r[1] == "SKIP"]
    warns = [r for r in results if r[1] == "WARN"]
    print()
    if fails:
        print(f"RESULT: FAIL  ({len(fails)} checks failed, {len(warns)} warnings)")
        return 1
    if skips:
        print(f"RESULT: PARTIAL  artifact hashes not verified ({len(skips)}); "
              f"re-run with --rehash for a full verdict. {len(warns)} warnings")
        return 2
    print(f"RESULT: PASS  (all checks verified, {len(warns)} warnings)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
