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
    handover_guard.py check   [--marker PATH] [--max-age-h N]
    handover_guard.py status  [--marker PATH]
Exit: 0 authorised / 1 refused / 2 usage error.
"""
import datetime
import hashlib
import json
import os
import stat
import subprocess
import sys

CANONICAL = "/home/joe/.local/state/qwenguard/HANDOVER.json"
MANIFEST = "/home/joe/LLM-Setup/configs/baselines/BASE-GSQ-001/manifest.json"
LANES = ("qwen4-lane-gpu0-nvme.service", "gsq-iq3s-262144.service")
# approvals must be the literal JSON true, nothing else
APPROVALS = ("endurance_qualification", "post_run_acceptance", "frozen_config_preserved",
             "integration_authority", "gpu_leases_released")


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


def unit_state(unit):
    try:
        out = subprocess.run(["systemctl", "--user", "show", unit,
                              "-p", "ActiveEnterTimestamp", "--value"],
                             capture_output=True, text=True, timeout=20).stdout.strip()
        return out
    except Exception:
        return ""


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
            got = unit_state(unit)
            claim = (lanes.get(unit) or {}).get("active_enter") if isinstance(lanes.get(unit), dict) else None
            if not claim:
                reasons.append(f"lanes.{unit}.active_enter missing")
            elif got and claim != got:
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
            max_age = float(rest[i + 1]); i += 2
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
