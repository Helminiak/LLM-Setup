#!/usr/bin/env python3
"""Provision the hidden suite sources a graded arm needs, reproducibly and verifiably.

Why this exists: the ENG05/ENG06/REAL hidden tests are deliberately not in every checkout, so a fresh
clone graded every attempt on those tasks as REFUSED and the arms counted that as a model rejection.
The fix is not to commit the hidden sources — it is to make their absence *loud* and their presence
*verifiable*: the digests are pinned in tools/campaign/hidden/HIDDEN-SUITES.sha256 (committed), the
bytes come from an authorised ref, and every file is checked against its pin before it is written.

    provision_hidden.py --check                 verify what is present, change nothing
    provision_hidden.py                         write missing files, refuse on any digest mismatch
    provision_hidden.py --ref <git-ref>         take the bytes from another authorised ref

Exit status: 0 = every pinned file is present and matches; 2 = something is missing or wrong.
A grader that is missing or wrong is an infrastructure-invalid result, never a model failure — see
runner.grade(), which returns accepted=None and outcome="infra_invalid" in that case.
"""
import argparse
import hashlib
import os
import subprocess
import sys

MANIFEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hidden", "HIDDEN-SUITES.sha256")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_REF = "origin/baseline/base-gsq-001"


def pinned(path=MANIFEST):
    rows = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            digest, rel = line.split(None, 1)
            if len(digest) != 64:
                raise SystemExit(f"malformed digest in {path}: {line!r}")
            rows.append((digest, rel.strip()))
    return rows


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def from_ref(ref, rel):
    p = subprocess.run(["git", "-C", ROOT, "show", f"{ref}:{rel}"],
                       capture_output=True)
    if p.returncode != 0:
        raise SystemExit(f"{rel} is not in {ref}: {p.stderr.decode(errors='replace').strip()[:200]}")
    return p.stdout


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="verify only")
    ap.add_argument("--ref", default=DEFAULT_REF)
    a = ap.parse_args(argv)

    rows = pinned()
    missing, wrong, ok = [], [], 0
    for digest, rel in rows:
        path = os.path.join(ROOT, rel)
        if os.path.exists(path):
            got = sha256_file(path)
            if got == digest:
                ok += 1
                continue
            wrong.append((rel, got, digest))
            if a.check:
                continue
            # a present file that disagrees with its pin is tampering or a stale copy: refuse
            raise SystemExit(f"REFUSED: {rel} hashes {got[:16]} but the pin says {digest[:16]}; "
                             f"delete it and re-run to re-provision from {a.ref}")
        missing.append((rel, digest))

    if a.check:
        for rel, digest in missing:
            print(f"MISSING   {rel} (expected {digest[:16]})")
        for rel, got, digest in wrong:
            print(f"MISMATCH  {rel} has {got[:16]}, pinned {digest[:16]}")
        print(f"{ok}/{len(rows)} pinned hidden files verified; {len(missing)} missing, {len(wrong)} wrong")
        return 0 if not missing and not wrong else 2

    wrote = 0
    for rel, digest in missing:
        data = from_ref(a.ref, rel)
        got = hashlib.sha256(data).hexdigest()
        if got != digest:
            raise SystemExit(f"REFUSED: {rel} from {a.ref} hashes {got[:16]}, pin says {digest[:16]}")
        path = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # 0600: these are hidden suites, not published test fixtures
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        wrote += 1
        print(f"provisioned {rel} ({digest[:16]})")
    print(f"{ok + wrote}/{len(rows)} verified; {wrote} written from {a.ref}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
