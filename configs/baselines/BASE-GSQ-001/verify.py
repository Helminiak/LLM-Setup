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
Exit: 0 PASS, 2 PARTIAL (artifact hashes not verified), 1 FAIL,
      3 EXCEPTION (--allow-pid-mismatch waived binary identity; never a pass)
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
    """Resolve the pid that owns the listening socket on 127.0.0.1:port.

    Exact address match only: a substring test on `--port <n>` would let `--port 189990`
    satisfy a request for 18999, and two lanes can advertise the same port on different
    addresses. Returns (pid, error).
    """
    ss = sh("ss -lntpH 2>/dev/null")
    owners = set()
    want = f"127.0.0.1:{port}"
    for line in ss.splitlines():
        fields = line.split()
        if len(fields) < 4:
            continue
        local = fields[3]
        if local != want:
            continue
        for tok in line.split("pid=")[1:]:
            try:
                owners.add(int(tok.split(",")[0]))
            except ValueError:
                continue
    if not owners:
        return None, f"no listener owns {want}"
    if len(owners) > 1:
        return None, f"{want} has multiple owners {sorted(owners)}"
    return owners.pop(), None


def cmdline(pid):
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return [a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a]
    except OSError:
        return []


# llama.cpp accepts short aliases for several launch flags. Checking only the long spelling
# is a false-pass path: `-b 1` sets the same option as `--batch-size 1`.
ALIASES = {
    "--batch-size": ["-b"],
    "--ubatch-size": ["-ub"],
    "--ctx-size": ["-c"],
    "--flash-attn": ["-fa"],
    "--parallel": ["-np"],
}


def _spellings(flag):
    return [flag] + ALIASES.get(flag, [])


def argv_value(argv, flag):
    """Return the EFFECTIVE value of `flag` (last occurrence, across all its aliases).

    CLI parsers take the last occurrence, so checking the first is a false-pass path:
    `--batch-size 2048 --batch-size 1` would verify as 2048. Aliases count as the same flag.
    """
    hits = []
    for i, a in enumerate(argv):
        for sp in _spellings(flag):
            if a == sp:
                if i + 1 < len(argv):
                    hits.append(argv[i + 1])
                break
            if a.startswith(sp + "="):
                hits.append(a.split("=", 1)[1])
                break
    return (hits[-1] if hits else None), len(hits)


def argv_count(argv, flag):
    n = 0
    for a in argv:
        if any(a == sp or a.startswith(sp + "=") for sp in _spellings(flag)):
            n += 1
    return n


def argv_present(argv, flag):
    """True if a boolean flag appears in any spelling."""
    return any(a == sp for sp in _spellings(flag) for a in argv)


def proc_environ(pid):
    try:
        with open(f"/proc/{pid}/environ", "rb") as f:
            raw = f.read().split(b"\0")
    except OSError:
        return {}
    out = {}
    for kv in raw:
        if b"=" in kv:
            k, v = kv.split(b"=", 1)
            out[k.decode()] = v.decode("utf-8", "replace")
    return out


def cgroup_limits(pid):
    """Walk the cgroup hierarchy and return every memory.max, nearest first."""
    try:
        with open(f"/proc/{pid}/cgroup") as f:
            rel = f.read().strip().split("::", 1)[-1]
    except OSError:
        return []
    out = []
    path = rel.lstrip("/")
    parts = path.split("/") if path else []
    for depth in range(len(parts), -1, -1):
        sub = "/".join(parts[:depth])
        p = os.path.join("/sys/fs/cgroup", sub, "memory.max")
        if os.path.exists(p):
            try:
                out.append((sub or "/", open(p).read().strip()))
            except OSError:
                pass
    return out



def mapped_ids(maps_text):
    """Set of (major, minor, inode) actually mapped, parsed from /proc/<pid>/maps fields
    `addr perms offset dev inode [path]`. A substring test on the inode number is wrong: inode
    1234 is a substring of 12345, of addresses and offsets, and the same inode number recurs on
    every filesystem."""
    out = set()
    for line in maps_text.splitlines():
        f = line.split(None, 5)
        if len(f) < 5:
            continue
        try:
            maj, mnr = (int(x, 16) for x in f[3].split(":"))
            ino = int(f[4])
        except ValueError:
            continue
        if ino:
            out.add((maj, mnr, ino))
    return out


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
    mode = next((x for x in m["runtime"].get("documented_modes", [])
                 if x.get("port") == a.port), None)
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
    pid_resolved, pid_err = pid_for_port(a.port)
    pid_trusted = True
    if a.pid is not None:
        pid = a.pid
        pid_trusted = (pid == pid_resolved)
        chk("serving.pid_owns_socket", pid_trusted,
            f"--pid {pid} vs socket owner {pid_resolved} ({pid_err or 'ok'})")
        if not pid_trusted:
            # An unowned pid is not this lane's identity; do not hash it and claim a verdict.
            pid = None
    else:
        pid = pid_resolved
    if pid is None or not os.path.exists(f"/proc/{pid}"):
        chk("serving.pid", False, pid_err or f"no listener resolved for :{a.port}")
        argv = []
    else:
        results.append(("serving.pid", "PASS", str(pid)))
        try:
            exe = os.path.realpath(f"/proc/{pid}/exe")
            # Hash through the live descriptor: hashing the resolved pathname would follow a
            # file replaced on disk after the process started.
            h = hashlib.sha256()
            with open(f"/proc/{pid}/exe", "rb") as fx:
                for chunk in iter(lambda: fx.read(4 << 20), b""):
                    h.update(chunk)
            exe_sha = h.hexdigest()
        except (OSError, PermissionError) as e:
            exe, exe_sha = None, None
            chk("serving.exe.readable", False, f"{exe or f'/proc/{pid}/exe'}: {e}")
        want_bin = m["runtime"]["binary"]["sha256"]
        if exe_sha and a.allow_pid_mismatch:
            # An identity exception must never read as a clean PASS.
            results.append(("serving.exe", "WARN",
                            f"{exe} sha {exe_sha[:16]}… (mismatch allowed by flag)"))
        elif exe_sha:
            chk("serving.exe.sha256", exe_sha == want_bin,
                f"{exe} -> {exe_sha[:16]}… vs {want_bin[:16]}…")

        argv = cmdline(pid)
        chk("serving.argv.present", bool(argv), f"{len(argv)} tokens")

        # device binding: both lanes run `--device CUDA0`, so the ONLY thing that separates
        # them is CUDA_VISIBLE_DEVICES. Checking argv alone cannot see it.
        # The expected GPU comes from the documented launch mode for this port
        # (manifest runtime.documented_modes, mirroring launch.sh usage), not one fixed value.
        mode = next((x for x in m["runtime"].get("documented_modes", [])
                     if x.get("port") == a.port), None)
        if mode is None:
            chk("serving.mode_documented", False, f":{a.port} is not a documented launch mode")
        else:
            got_env = proc_environ(pid).get("CUDA_VISIBLE_DEVICES")
            chk("serving.env.CUDA_VISIBLE_DEVICES", got_env == mode["gpu"],
                f"{got_env!r} vs {mode['gpu']!r} (mode :{a.port})")


    # ---- 3. argv contract ---------------------------------------------------
    if argv:
        eff = m["configuration"]
        runtime = m["runtime"]

        def av(flag):
            return argv_value(argv, flag)[0]

        expect = [
            ("model", av("-m"), m["model"]["files"]["foundation"]["path"]),
            ("ple", av("--ple"), m["model"]["files"]["engram_ple"]["path"]),
            ("mmproj", av("--mmproj"), m["model"]["files"]["mmproj"]["path"]),
            ("ctx", av("--ctx-size"), str(eff["context"])),
            ("cache_k", av("--cache-type-k"), "f16"),
            ("cache_v", av("--cache-type-v"), "f16"),
            ("flash_attn", av("--flash-attn"), "on"),
            ("spec_type", av("--spec-type"), eff["mtp"]["type"]),
            ("spec_depth", av("--spec-draft-n-max"), str(eff["mtp"]["depth"])),
            ("batch", av("--batch-size"), str(eff["batch"])),
            ("ubatch", av("--ubatch-size"), str(eff["micro_batch"])),
            ("parallel", av("--parallel"), str(eff["slots"])),
            ("split_mode", av("--split-mode"), "none"),
            ("device", av("--device"), "CUDA0"),
            ("ngl", av("-ngl"), "999"),
            ("fit", av("--fit"), "off"),
            ("reasoning_effort", av("--reasoning-effort"), "xhigh"),
            ("alias", av("--alias"), (mode or {}).get("alias") or m["service"]["alias"]),
        ]
        # boolean flags carry no value, so they are checked by presence
        chk("argv.no_context_shift", argv_present(argv, "--no-context-shift"),
            "missing --no-context-shift: prompt cache can shift context under you")
        chk("argv.jinja", argv_present(argv, "--jinja"), "missing --jinja")
        for name, got, want in expect:
            chk(f"argv.{name}", got == want, f"{got!r} vs {want!r}")

        # duplicate launch flags are a false-pass path (last occurrence wins in the parser)
        dup = [f for f in ("-m", "--ctx-size", "--cache-type-k", "--cache-type-v", "--batch-size",
                           "--ubatch-size", "--spec-type", "--spec-draft-n-max", "--device", "-ngl")
               if argv_count(argv, f) > 1]
        chk("argv.no_duplicate_flags", not dup, f"duplicated: {dup}" if dup else "")

        # an adapter must not appear when the baseline declares none
        lora_flags = [f for f in ("--lora", "--lora-scaled", "--control-vector",
                                  "--control-vector-scaled", "--control-vector-layer-range")
                      if argv_count(argv, f)]
        if not eff.get("lora"):
            chk("argv.no_unapproved_adapter", not lora_flags, f"found {lora_flags}" if lora_flags else "")
        else:
            chk("argv.lora", av("--lora") == str(eff["lora"]), f"{av('--lora')!r} vs {eff['lora']!r}")

        # Penalties. Passed: the value must equal the baseline (FAIL otherwise). Not passed: the
        # build default applies, so it is a WARN only when the manifest records that default
        # (penalties.build_default) as equal to the baseline; an unrecorded or different
        # default is a FAIL. Values printed here come from the manifest, not from literals.
        pen = m["configuration"]["penalties"]
        bdef = pen.get("build_default") or {}
        for flag, key in (("--repeat-penalty", "repeat_penalty"),
                          ("--repeat-last-n", "repeat_last_n")):
            want = pen[key]
            got = av(flag)
            if got is not None:
                try:
                    ok = float(got) == float(want)
                except ValueError:
                    ok = False
                chk(f"argv.{key}", ok, f"{got!r} vs {want!r}")
            elif key in bdef and float(bdef[key]) == float(want):
                results.append((f"argv.{key}", "WARN",
                                f"not passed; build default {bdef[key]!r} "
                                f"({bdef.get(key + '_evidence', 'no evidence recorded')}) "
                                f"equals baseline {want!r}"))
            else:
                chk(f"argv.{key}", False,
                    f"not passed and build default {bdef.get(key)!r} is not recorded as {want!r}")

        # cgroup: a readable limit is not a sufficient limit. The 4 GiB worker scope that
        # silently OOM-killed this model was "readable" too.
        limits = cgroup_limits(pid) if pid else []
        if not limits:
            # Absence of evidence is not evidence of headroom. An unreadable hierarchy could be
            # hiding exactly the 4 GiB cap that OOM-killed this model before.
            chk("cgroup.readable", False, "cannot read any memory.max in the cgroup hierarchy")
        else:
            nearest_path, nearest = limits[0]
            floor_gib = 8  # sustained ~240K-token traffic needs ~8 GiB
            val = nearest
            ok = val == "max" or (val.isdigit() and int(val) >= floor_gib * 1024**3)
            chk("cgroup.memory_max_floor", ok, f"{nearest_path} = {val} (floor {floor_gib} GiB)")
            results.append(("cgroup.memory_max", "PASS", f"{nearest_path} = {nearest}"))
            stricter = [(p, v) for p, v in limits[1:]
                        if v != "max" and (v.isdigit() and int(v) < floor_gib * 1024**3)]
            chk("cgroup.ancestors_not_stricter", not stricter, f"{stricter}" if stricter else "")


    # ---- 3b. artifacts must be the ones this process actually maps ---------
    # Hashing a file on disk says nothing about what a running process loaded. Compare the
    # mapped inode for each artifact against the inode on disk.
    if pid and os.path.exists(f"/proc/{pid}/maps"):
        try:
            maps = open(f"/proc/{pid}/maps").read()
        except OSError:
            maps = ""
        ids = mapped_ids(maps)
        for key, spec in m["model"]["files"].items():
            path = spec["path"]
            try:
                st = os.stat(path)
            except OSError:
                continue
            ino = st.st_ino
            mapped = (os.major(st.st_dev), os.minor(st.st_dev), ino) in ids
            if key == "mmproj" and not mapped:
                # The vision projector is read into memory and closed during load; it is not
                # expected in maps. Runtime evidence for it is the advertised capability.
                caps = []
                try:
                    with urllib.request.urlopen(
                            f"http://127.0.0.1:{a.port}/v1/models", timeout=8) as r:
                        doc = json.loads(r.read())
                    # llama.cpp reports capabilities on its own model objects, not on data[]
                    for holder in (doc.get("models") or [{}])[0], (doc.get("data") or [{}])[0]:
                        caps += list(holder.get("capabilities") or [])
                except Exception:
                    pass
                caps = [str(c).lower() for c in caps]
                chk("mmproj.vision_capability", any(c in caps for c in ("multimodal", "vision")),
                    f"mmproj is not mapped (normal) and capabilities={caps}")
            else:
                chk(f"mapped.{key}", mapped,
                    f"inode {ino} of {os.path.basename(path)} "
                    f"{'found' if mapped else 'NOT found'} in /proc/{pid}/maps")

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
    if a.allow_pid_mismatch:
        # An explicit identity exception is never a clean pass, whatever else verified.
        print(f"RESULT: EXCEPTION  binary identity was waived by --allow-pid-mismatch "
              f"({len(warns)} warnings); this is not a verification of the recorded binary")
        return 3
    if skips:
        print(f"RESULT: PARTIAL  artifact hashes not verified ({len(skips)}); "
              f"re-run with --rehash for a full verdict. {len(warns)} warnings")
        return 2
    print(f"RESULT: PASS  (all checks verified, {len(warns)} warnings)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
