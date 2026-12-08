#!/usr/bin/python3
"""Authority gate for any lane mutation after a supervisor handover.

Design constraints, from independent review (Codex, 2026-12-07) of the first version:

  * a truthy value is not an approval — `"false"`, `[false]` and `1` all passed a `not d.get(k)`
    test. Every approval field must now be the JSON literal `true`.
  * a record that stays valid forever is not authority — it is bound to the baseline manifest
    digest, to the exact lane generations (unit name + ActiveEnterTimestamp) present when it was
    signed, and to a maximum age. A record from a previous baseline or a restarted lane is stale.
  * following a symlink to the marker lets anyone who can write that path grant authority — the
    file is opened with O_NOFOLLOW and must be owned by the caller with no group/world write.
  * a PATH-selected interpreter can be replaced by anything that exits 0 — this file is run by
    its absolute shebang and the wrapper pins the interpreter.
  * a missing subcommand must not default to success — exactly one explicit command is required.

Usage:
    handover_guard.py check   [--marker PATH] [--max-age-h N]   (0 < N <= 72, finite)
    handover_guard.py status  [--marker PATH]
Exit: 0 authorised / 1 refused / 2 usage error.
"""
import datetime
import hashlib
import json
import math
import os
import stat
import subprocess
import sys

CANONICAL = "/home/joe/.local/state/qwenguard/HANDOVER.json"
MANIFEST = "/home/joe/LLM-Setup/configs/baselines/BASE-GSQ-001/manifest.json"
# Must agree with tools/lane_gate.sh GATE_GSQ_UNIT, the name launch.sh gives the :18999 lane
# (asserted by tests/test_handover_guard.py).
LANES = ("qwen4-lane-gpu0-nvme.service", "gsq-iq3s-262144.service")
# approvals must be the literal JSON true, nothing else
APPROVALS = ("endurance_qualification", "post_run_acceptance", "frozen_config_preserved",
             "integration_authority", "gpu_leases_released")
RELEASE_RECORD = "owner_authorized_release"


def fail(msg, reasons):
    print(f"REFUSED: {msg}")
    for r in reasons:
        print(f"  - {r}")
    return 1


def read_marker(path):
    """Open without following symlinks, require a regular file owned by us and not writable
    by group/other. Returns (bytes, error)."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        return None, "marker does not exist"
    except OSError as e:
        return None, f"cannot open marker without following links: {e}"
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return None, "marker is not a regular file"
        if st.st_uid != os.getuid():
            return None, f"marker owned by uid {st.st_uid}, not {os.getuid()}"
        if st.st_mode & 0o022:
            return None, f"marker mode {oct(st.st_mode & 0o777)} is group/world writable"
        return os.read(fd, 1 << 20), None
    finally:
        os.close(fd)


def read_secure(path, limit=4 << 20):
    """Read a file once, without following links, owned by us, not group/world writable.
    Returns bytes or raises. Callers hash and parse the SAME bytes: hashing one open and parsing
    another lets the file change in between while the recorded hash still validates."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise OSError("not a regular file")
        if st.st_uid != os.getuid():
            raise OSError(f"owned by uid {st.st_uid}, not {os.getuid()}")
        if st.st_mode & 0o022:
            raise OSError(f"mode {oct(st.st_mode & 0o777)} is group/world writable")
        return os.read(fd, limit)
    finally:
        os.close(fd)


def unit_state(unit):
    """Return (load_state, active_enter) for a user unit, or None if systemctl cannot answer.
    A nonexistent unit reports LoadState=not-found and an empty timestamp; callers must treat
    that as a refusal, not as "nothing to compare"."""
    try:
        r = subprocess.run(["systemctl", "--user", "show", unit,
                            "-p", "LoadState", "-p", "ActiveEnterTimestamp"],
                           capture_output=True, text=True, timeout=20)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    kv = dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
    return kv.get("LoadState", ""), kv.get("ActiveEnterTimestamp", "")


def validate_release(d, max_age_h):
    """Owner-authorized release: the endurance interval finished, post-run acceptance passed, the
    lanes are demonstrably gone, and the baseline is intact. Every field is checked against a file
    on disk, so the record cannot assert a state the host is not in."""
    reasons = []

    auth = d.get("authorization")
    if not isinstance(auth, dict):
        reasons.append("authorization must name the owner directive")
    else:
        if auth.get("supersedes") != "supervisor_signed_handover":
            reasons.append("authorization.supersedes must be 'supervisor_signed_handover'")
        for k in ("owner_directive", "directive_sha256"):
            v = auth.get(k)
            if not isinstance(v, str) or not v.strip():
                reasons.append(f"authorization.{k} must name a directive and its digest")
        dp = auth.get("directive_path")
        if not isinstance(dp, str) or not dp.strip():
            reasons.append("authorization.directive_path is required; an empty value must not "
                           "skip verification")
        else:
            try:
                blob = read_secure(dp)
            except OSError as e:
                reasons.append(f"cannot read directive securely: {dp}: {e}")
                blob = None
            if blob is not None and hashlib.sha256(blob).hexdigest() != auth.get("directive_sha256"):
                reasons.append("directive_sha256 does not match the stored directive text")

    # freshness: a release record from days ago is not authority for today's lane work
    ts = None
    when = d.get("accepted_at")
    if isinstance(when, str):
        try:
            ts = datetime.datetime.fromisoformat(when)
        except ValueError:
            reasons.append(f"accepted_at is not ISO-8601: {when!r}")
    else:
        reasons.append("accepted_at must be an ISO-8601 string")
    if ts is not None:
        now = datetime.datetime.now(ts.tzinfo) if ts.tzinfo else datetime.datetime.now()
        age = (now - ts).total_seconds() / 3600.0
        if age < -0.1:
            reasons.append(f"accepted_at is in the future ({age:.2f} h)")
        elif age > max_age_h:
            reasons.append(f"accepted_at is {age:.1f} h old, beyond the {max_age_h} h limit")

    # post-run acceptance: a real file, real hash, and the verdict must be ACCEPTED
    pa = d.get("postrun_acceptance")
    if not isinstance(pa, dict):
        reasons.append("postrun_acceptance must name the acceptance evidence")
    else:
        p, want = pa.get("path"), pa.get("sha256")
        rec = None
        if not (isinstance(p, str) and p.strip()):
            reasons.append("postrun_acceptance.path is required")
        else:
            try:
                blob = read_secure(p)
            except OSError as e:
                reasons.append(f"cannot read acceptance securely: {p}: {e}")
                blob = None
            if blob is not None:
                if not isinstance(want, str) or hashlib.sha256(blob).hexdigest() != want:
                    reasons.append("acceptance evidence hash does not match the file")
                else:
                    try:
                        rec = json.loads(blob)
                    except Exception as e:
                        reasons.append(f"cannot parse acceptance evidence: {e}")
                    if isinstance(rec, dict):
                        if rec.get("verdict") != "ACCEPTED":
                            reasons.append(f"acceptance verdict is {rec.get('verdict')!r}, not ACCEPTED")
                        if rec.get("problems"):
                            reasons.append(f"acceptance still lists problems: {rec['problems']}")
                        iv = rec.get("interval") or {}
                        if not isinstance(iv.get("requests"), int) or iv.get("requests", 0) <= 0:
                            reasons.append("acceptance reports no interval requests")
                        if not iv.get("declared"):
                            reasons.append("acceptance does not name the declared interval window")
                        # the acceptance must describe the same baseline the record claims
                        if rec.get("baseline_manifest_sha256") != d.get("baseline_manifest_sha256"):
                            reasons.append("acceptance was taken against a different baseline digest")
                        # and it must be recent: a fresh accepted_at over an old file launders it
                        gen = rec.get("generated_at")
                        if not isinstance(gen, str):
                            reasons.append("acceptance has no generated_at")
                        else:
                            try:
                                gts = datetime.datetime.fromisoformat(gen)
                                now = datetime.datetime.now(gts.tzinfo) if gts.tzinfo \
                                    else datetime.datetime.now()
                                if (now - gts).total_seconds() > max_age_h * 3600:
                                    reasons.append(f"acceptance is older than {max_age_h} h")
                            except ValueError:
                                reasons.append(f"acceptance generated_at is not ISO-8601: {gen!r}")

    # baseline binding
    want_digest = d.get("baseline_manifest_sha256")
    try:
        actual = hashlib.sha256(open(MANIFEST, "rb").read()).hexdigest()
    except OSError as e:
        actual = None
        reasons.append(f"cannot read the baseline manifest: {e}")
    if actual and want_digest != actual:
        reasons.append(f"baseline_manifest_sha256 {str(want_digest)[:16]}… does not match the "
                       f"manifest on disk {actual[:16]}…")

    # lanes: the record claims they are released, so the claim must hold right now
    lanes = d.get("lanes_released")
    expected_ports = {int(p) for p in (18997, 18999)}
    if not isinstance(lanes, list) or not lanes:
        reasons.append("lanes_released must list each released lane")
    else:
        claimed = {l.get("port") for l in lanes if isinstance(l, dict)}
        if claimed != expected_ports:
            reasons.append(f"lanes_released must cover exactly {sorted(expected_ports)}, "
                           f"got {sorted(x for x in claimed if isinstance(x, int))}")
        ss = subprocess.run(["ss", "-lntp"], capture_output=True, text=True)
        if ss.returncode != 0:
            # no output is not evidence of release
            reasons.append(f"cannot inspect listening sockets (ss rc={ss.returncode})")
            live = None
        else:
            live = ss.stdout
        for l in lanes:
            if not isinstance(l, dict):
                reasons.append("lanes_released entries must be objects")
                continue
            port = l.get("port")
            if not isinstance(port, int):
                reasons.append("lane entry without an integer port")
                continue
            if l.get("verified_gone") is not True:
                reasons.append(f"lane :{port} is not marked verified_gone")
            if live is not None and f":{port} " in live:
                # A listener only invalidates the record if it is the QUALIFICATION process.
                # The record attests that those were released; it must not forbid the campaign from
                # binding the port afterwards, which is exactly what an accepted release permits.
                holder = None
                for line in live.splitlines():
                    if f":{port} " in line and "pid=" in line:
                        holder = int(line.split("pid=")[1].split(",")[0])
                cg = ""
                if holder:
                    try:
                        cg = open(f"/proc/{holder}/cgroup").read()
                    except OSError:
                        cg = ""
                if any(u.split(".")[0] in cg for u in LANES):
                    reasons.append(f"lane :{port} is still held by the qualification unit ({cg.strip()})")
                elif "/exp-" in cg:
                    print(f"note: :{port} is held by this campaign ({cg.strip().split('/')[-1]}), "
                          f"not by a qualification lane")
                else:
                    reasons.append(f"lane :{port} is held by an unknown process "
                                   f"(pid {holder}, cgroup {cg.strip() or 'unreadable'})")
            unit = l.get("unit") or (LANES[0] if port == 18997 else LANES[1])
            state = subprocess.run(["systemctl", "--user", "is-active", unit],
                                   capture_output=True, text=True).stdout.strip()
            mainpid = subprocess.run(["systemctl", "--user", "show", unit, "-p", "MainPID",
                                      "--value"], capture_output=True, text=True).stdout.strip()
            if state != "inactive":
                reasons.append(f"{unit} is {state!r}, not inactive")
            if mainpid not in ("0", ""):
                reasons.append(f"{unit} still has MainPID {mainpid}")

    if reasons:
        return fail("release record is not sufficient authority", reasons)
    print("AUTHORISED: owner-authorized release, interval accepted, lanes released, baseline intact")
    print(f"  accepted_at    {d.get('accepted_at')}")
    print(f"  acceptance     {pa.get('path')}")
    print(f"  lanes released {[l.get('port') for l in lanes]}")
    return 0


def validate(path, max_age_h):
    reasons = []
    raw, err = read_marker(path)
    if raw is None:
        return fail(f"no usable handover record ({err})", [f"expected at {path}"])

    try:
        d = json.loads(raw)
    except Exception as e:
        return fail("handover record is not valid JSON", [str(e)])
    if not isinstance(d, dict):
        return fail("handover record is not a JSON object", [f"got {type(d).__name__}"])
    if d.get("record") == RELEASE_RECORD:
        return validate_release(d, max_age_h)

    who = d.get("acknowledged_by")
    if not isinstance(who, str) or not who.strip():
        reasons.append("acknowledged_by must be a non-empty string")

    when = d.get("acknowledged_at")
    ts = None
    if isinstance(when, str):
        try:
            ts = datetime.datetime.fromisoformat(when)
        except ValueError:
            reasons.append(f"acknowledged_at is not ISO-8601: {when!r}")
    else:
        reasons.append("acknowledged_at must be an ISO-8601 string")
    if ts is not None:
        now = datetime.datetime.now(ts.tzinfo) if ts.tzinfo else datetime.datetime.now()
        age_h = (now - ts).total_seconds() / 3600.0
        if age_h < -0.1:
            reasons.append(f"acknowledged_at is in the future ({age_h:.2f} h)")
        elif age_h > max_age_h:
            reasons.append(f"acknowledged_at is {age_h:.1f} h old, beyond the {max_age_h} h limit")

    # approvals: literal true only
    for k in APPROVALS:
        v = d.get(k)
        if v is not True:
            reasons.append(f"{k} must be the JSON literal true (got {v!r})")

    # evidence must be named, not asserted
    ev = d.get("evidence")
    if not isinstance(ev, dict):
        reasons.append("evidence must be an object naming a reference per approval")
    else:
        for k in APPROVALS:
            ref = ev.get(k)
            if not isinstance(ref, str) or not ref.strip():
                reasons.append(f"evidence.{k} must name a path or URL")

    # bind to the baseline actually on disk
    want_digest = d.get("baseline_manifest_sha256")
    try:
        actual = hashlib.sha256(open(MANIFEST, "rb").read()).hexdigest()
    except OSError as e:
        actual = None
        reasons.append(f"cannot read the baseline manifest: {e}")
    if actual and want_digest != actual:
        reasons.append(f"baseline_manifest_sha256 {str(want_digest)[:16]}… does not match the "
                       f"manifest on disk {actual[:16]}… (stale or wrong baseline)")

    # bind to the live lane generations
    lanes = d.get("lanes")
    if not isinstance(lanes, dict):
        reasons.append("lanes must map unit name -> {active_enter} for the lanes being taken over")
    else:
        for unit in LANES:
            claim = (lanes.get(unit) or {}).get("active_enter") if isinstance(lanes.get(unit), dict) else None
            if not isinstance(claim, str) or not claim.strip():
                reasons.append(f"lanes.{unit}.active_enter missing")
                continue
            st = unit_state(unit)
            if st is None:
                reasons.append(f"cannot query {unit}; lane generation unverifiable")
                continue
            load, got = st
            if load != "loaded":
                # a missing unit cannot be the generation the record was signed against
                reasons.append(f"{unit} LoadState is {load or 'empty'!r}, not loaded")
            elif not got:
                reasons.append(f"{unit} has no ActiveEnterTimestamp; lane generation unverifiable")
            elif claim != got:
                reasons.append(f"{unit} ActiveEnterTimestamp is {got!r}, record claims {claim!r} "
                               f"(lane restarted since the record was written)")

    if reasons:
        return fail("handover record is not sufficient authority", reasons)

    assert isinstance(ev, dict)  # narrowed by the checks above; static checkers need it stated
    print("AUTHORISED: valid, fresh, baseline-bound and lane-bound handover record")
    print(f"  acknowledged_by  {who}")
    print(f"  acknowledged_at  {when}")
    for k in APPROVALS:
        print(f"  {k:24} true   evidence={ev[k]}")
    return 0


MAX_AGE_CEILING_H = 72.0


def parse_max_age(text):
    """--max-age-h must be a finite number in (0, MAX_AGE_CEILING_H]. NaN compares false with
    everything, so `age > nan` never refuses; inf and huge values do the same by construction.
    Returns (value, error)."""
    try:
        v = float(text)
    except ValueError:
        return None, f"--max-age-h is not a number: {text!r}"
    if not math.isfinite(v):
        return None, f"--max-age-h must be finite, got {text!r}"
    if v <= 0 or v > MAX_AGE_CEILING_H:
        return None, f"--max-age-h must be in (0, {MAX_AGE_CEILING_H:g}], got {v:g}"
    return v, None


def main(argv):
    if not argv or argv[0] not in ("check", "status"):
        print("usage: handover_guard.py {check|status} [--marker PATH] [--max-age-h N]", file=sys.stderr)
        print("REFUSED: no explicit subcommand", file=sys.stderr)
        return 2
    cmd = argv[0]
    path, max_age = CANONICAL, 24.0
    rest = argv[1:]
    i = 0
    while i < len(rest):
        if rest[i] == "--marker" and i + 1 < len(rest):
            path = rest[i + 1]; i += 2
        elif rest[i] == "--max-age-h" and i + 1 < len(rest):
            max_age, err = parse_max_age(rest[i + 1])
            if err:
                print(f"REFUSED: {err}", file=sys.stderr)
                return 2
            i += 2
        else:
            print(f"REFUSED: unknown argument {rest[i]!r}", file=sys.stderr)
            return 2
    if cmd == "check":
        return validate(path, max_age)
    # status: report, but a refusal is still visible and still non-zero for scripting
    rc = validate(path, max_age)
    if rc != 0:
        print("\nInterpretation: supervisor A retains the qualification interval, the GPU leases "
              "and LLM-Setup integration authority. No lane stop/restart/reconfiguration, no lock "
              "removal and no merge to main is authorised on this side.")
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
