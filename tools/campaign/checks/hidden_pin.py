#!/usr/bin/env python3
"""Pin the hidden suite a grader runs, not just the grader itself.

checkrun.py refuses to execute a grader that does not match `checks/SHA256SUMS`, but a grader that
resolves its hidden test through an environment variable can still be pointed at a forged suite — the
grader file is genuine and the score comes from something else. Review demonstrated exactly that with
an inherited `ENG05_HIDDEN`.

Every grader therefore calls `verify(path)` before it runs its suite: the file must match the digest
recorded in `results/dual-gpu-ab-2026-12-07/eng/HIDDEN-SUITES.sha256`, which travels with the tree
and is itself checked against the committed blobs by the suite validator.
"""
import hashlib
import os
import sys

MANIFEST_REL = ("results", "dual-gpu-ab-2026-12-07", "eng", "HIDDEN-SUITES.sha256")
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))


def manifest():
    path = os.path.join(_ROOT, *MANIFEST_REL)
    out = {}
    with open(path) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            digest, name = line.split(None, 1)
            out[os.path.normpath(name.strip())] = digest
    return out


def verify(path):
    """Return (ok, reason). Refuses a hidden suite that is absent or does not match the manifest."""
    p = os.path.normpath(path)
    try:
        rel = os.path.relpath(p, _ROOT)
    except ValueError:
        return False, f"{p} is outside the checkout"
    entry = manifest().get(rel)
    if entry is None:
        return False, f"{rel} is not listed in HIDDEN-SUITES.sha256"
    if not os.path.isfile(p):
        return False, f"{p} does not exist (restore it from origin/baseline/base-gsq-001)"
    got = hashlib.sha256(open(p, "rb").read()).hexdigest()
    if got != entry:
        return False, (f"{rel} does not match its recorded digest "
                       f"(recorded {entry[:12]}, actual {got[:12]})")
    return True, "pinned"


def require(path):
    """verify() or exit non-zero with the reason on stdout (the runner reads the exit status)."""
    ok, reason = verify(path)
    if not ok:
        print(f"REFUSED: hidden suite not pinned: {reason}")
        sys.exit(1)
    return path
