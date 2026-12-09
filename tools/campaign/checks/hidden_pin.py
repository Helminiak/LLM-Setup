#!/usr/bin/env python3
"""Pin the hidden suite a grader runs, not just the grader that runs it.

checkrun.py refuses to execute a grader that does not match `checks/SHA256SUMS`. That pins the script
which reads the result, not the suite which computes it, and two review rounds defeated the first
version of this module because the manifest itself was an unauthenticated file in the working tree:

  * an inherited `ENG05_HIDDEN` pointed eng05_grade at a forged suite (scored 28/28 for a raising
    candidate);
  * then, with the environment closed, editing the suite *and* its digest line in
    `HIDDEN-SUITES.sha256` still scored 28/28 — the manifest was a writable trust root.

The manifest is therefore authenticated against the committed blob in HEAD before it is trusted, and
it may not be a symlink. A checkout with no git history cannot authenticate it and is refused: fail
closed, with the reason printed, rather than grade on an unanchored list.
"""
import hashlib
import os
import subprocess
import sys

MANIFEST_REL = ("results", "dual-gpu-ab-2026-12-07", "eng", "HIDDEN-SUITES.sha256")
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
_CACHE = {}


class Refused(Exception):
    pass


def _manifest_path():
    return os.path.join(_ROOT, *MANIFEST_REL)


def _authenticated_manifest():
    """Parse the manifest only after its own bytes match the committed blob at HEAD."""
    if "manifest" in _CACHE:
        return _CACHE["manifest"]
    path = _manifest_path()
    rel = "/".join(MANIFEST_REL)
    if os.path.islink(path):
        raise Refused(f"{rel} is a symlink; the manifest must be the committed file")
    if not os.path.isfile(path):
        raise Refused(f"{rel} is missing or not a regular file; restore it from origin/main")
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        raise Refused(f"cannot read {rel}: {e}")
    # GIT_DIR and friends override -C, so an inherited GIT_DIR pointed this check at another
    # repository whose manifest blessed a forged suite. Git runs with a sanitised environment.
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        r = subprocess.run(["git", "-C", _ROOT, "show", f"HEAD:{rel}"],
                           capture_output=True, env=clean)
    except OSError as e:
        raise Refused(f"cannot authenticate {rel}: git is unavailable ({e})")
    if r.returncode != 0:
        raise Refused(f"cannot authenticate {rel}: no committed blob at HEAD "
                      f"(not a git checkout, or the manifest is uncommitted)")
    want = hashlib.sha256(r.stdout).hexdigest()
    got = hashlib.sha256(raw).hexdigest()
    if want != got:
        raise Refused(f"{rel} does not match its committed blob at HEAD "
                      f"(HEAD {want[:12]}, working tree {got[:12]})")
    out = {}
    try:
        text = raw.decode()
    except UnicodeDecodeError as e:
        raise Refused(f"{rel} is not valid UTF-8: {e}")
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            raise Refused(f"{rel} has a malformed line: {line[:60]!r}")
        digest, name = parts
        out[os.path.normpath(name.strip())] = digest
    _CACHE["manifest"] = out
    return out


def verify(path):
    """Return (ok, reason). A refusal is a result, not a crash, so a non-path input is one too."""
    if not isinstance(path, (str, bytes, os.PathLike)):
        return False, f"no suite path given ({path!r})"
    try:
        p = os.path.normpath(path)
    except (TypeError, ValueError) as e:
        return False, f"unusable suite path {path!r}: {e}"
    try:
        rel = os.path.relpath(p, _ROOT)
    except ValueError:
        return False, f"{p} is outside the checkout"
    try:
        entry = _authenticated_manifest().get(rel)
    except Refused as e:
        return False, str(e)
    if entry is None:
        return False, f"{rel} is not listed in HIDDEN-SUITES.sha256"
    if os.path.islink(p):
        return False, f"{p} is a symlink; the suite must be the file whose digest is recorded"
    if not os.path.isfile(p):
        return False, f"{p} does not exist (restore it from origin/baseline/base-gsq-001)"
    try:
        with open(p, "rb") as f:
            got = hashlib.sha256(f.read()).hexdigest()
    except OSError as e:
        return False, f"{p} cannot be read ({e}); the digest cannot be verified"
    if got != entry:
        return False, (f"{rel} does not match its recorded digest "
                       f"(recorded {entry[:12]}, actual {got[:12]})")
    return True, "pinned"


EX_CONFIG = 78  # sysexits.h: the suite this grader needs is not configured. Reserved for refusal.


def require(path):
    """verify() or exit with EX_CONFIG and the reason on stdout.

    The exit STATUS is the trusted channel, not the text: a candidate can print anything, and the
    first version of the runner classified infrastructure-invalid by substring-matching output, so a
    candidate that printed "hidden suite not pinned" was scored as infrastructure (Codex review
    2026-12-09, second pass). A candidate cannot choose the grader's exit code, and no grader uses 78
    for a wrong answer.
    """
    ok, reason = verify(path)
    if not ok:
        print(f"REFUSED: hidden suite not pinned: {reason}")
        sys.exit(EX_CONFIG)
    return path
