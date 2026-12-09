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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("CAMPAIGN_ROOT") or os.path.dirname(os.path.dirname(HERE))
MANIFEST_REL = os.path.join("tools", "campaign", "hidden", "HIDDEN-SUITES.sha256")
MANIFEST = os.path.join(ROOT, MANIFEST_REL)
EXPECTED_FILES = 11
DEFAULT_REF = "origin/baseline/base-gsq-001"
AUTHORITY_REF = "origin/main"   # HEAD blessed an edited pin file; only the published ref is authority

# Fail-closed rules added after review (2026-12-09): the pin file is authenticated against a committed
# copy, the file count is fixed, and no entry may escape the checkout by path or by symlink.


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def git_show(ref, rel):
    # GIT_DIR / GIT_WORK_TREE override -C and could point the authority check at another repository
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    p = subprocess.run(["git", "-C", ROOT, "show", f"{ref}:{rel}"], capture_output=True, env=clean)
    return p.stdout if p.returncode == 0 else None


def manifest_authority():
    """The pin file must match a committed copy. Returns (ref, sha256) or refuses."""
    if not os.path.exists(MANIFEST):
        raise SystemExit(f"REFUSED: {MANIFEST} does not exist")
    local = sha256_file(MANIFEST)
    data = git_show(AUTHORITY_REF, MANIFEST_REL)
    if data is None:
        raise SystemExit(f"REFUSED: {MANIFEST_REL} is not in {AUTHORITY_REF}; a pin file that is not "
                         f"published cannot be an authority")
    if sha256_bytes(data) != local:
        raise SystemExit(f"REFUSED: the pin file differs from {AUTHORITY_REF} "
                         f"({sha256_bytes(data)[:12]} published, {local[:12]} here); publish the pin "
                         f"change before provisioning with it")
    return AUTHORITY_REF, local


def safe_rel(rel):
    if os.path.isabs(rel) or (len(rel) > 1 and rel[1] == ":"):
        raise SystemExit(f"REFUSED: absolute path in the pin file: {rel!r}")
    if ".." in os.path.normpath(rel).split(os.sep):
        raise SystemExit(f"REFUSED: path traversal in the pin file: {rel!r}")
    return rel


def assert_contained(rel):
    """No symlinked component between ROOT and the destination; the realpath stays inside ROOT."""
    cur = ROOT
    for part in rel.split(os.sep)[:-1]:
        cur = os.path.join(cur, part)          # accumulate: a nested symlink was missed before
        if os.path.islink(cur):
            raise SystemExit(f"REFUSED: {cur} is a symlink; a pinned file may not be written through "
                             f"a link that leaves the checkout")
    path = os.path.join(ROOT, rel)
    if not os.path.realpath(path).startswith(os.path.realpath(ROOT) + os.sep):
        raise SystemExit(f"REFUSED: {path} resolves outside {ROOT}")
    return path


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
            rows.append((digest, safe_rel(rel.strip())))
    if len(rows) != EXPECTED_FILES:
        raise SystemExit(f"REFUSED: the pin file lists {len(rows)} files, {EXPECTED_FILES} are required; "
                         f"a removed entry is how an incomplete suite would certify itself")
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

    authority, digest = manifest_authority()
    rows = pinned()
    missing, wrong, ok = [], [], 0
    for pin, rel in rows:
        path = assert_contained(rel)
        if os.path.exists(path):
            got = sha256_file(path)
            if got == pin:
                ok += 1
                continue
            wrong.append((rel, got, pin))
            if a.check:
                continue
            # a present file that disagrees with its pin is tampering or a stale copy: refuse
            raise SystemExit(f"REFUSED: {rel} hashes {got[:16]} but the pin says {pin[:16]}; "
                             f"delete it and re-run to re-provision from {a.ref}")
        missing.append((rel, pin))

    if a.check:
        for rel, pin in missing:
            print(f"MISSING   {rel} (expected {pin[:16]})")
        for rel, got, pin in wrong:
            print(f"MISMATCH  {rel} has {got[:16]}, pinned {pin[:16]}")
        print(f"{ok}/{len(rows)} pinned hidden files verified (pin file authenticated against "
              f"{authority} {digest[:12]}); {len(missing)} missing, {len(wrong)} wrong")
        return 0 if not missing and not wrong else 2

    wrote = 0
    for rel, pin in missing:
        data = git_show(a.ref, rel)
        if data is None:
            raise SystemExit(f"REFUSED: {rel} is not in {a.ref}")
        got = sha256_bytes(data)
        if got != pin:
            raise SystemExit(f"REFUSED: {rel} from {a.ref} hashes {got[:16]}, pin says {pin[:16]}")
        path = assert_contained(rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # 0600 and O_NOFOLLOW: hidden suites, written only where the pin points
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        wrote += 1
        print(f"provisioned {rel} ({pin[:16]})")
    print(f"{ok + wrote}/{len(rows)} verified; {wrote} written from {a.ref}; "
          f"pin file authenticated against {authority}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
