#!/usr/bin/env python3
"""Text assertions on a model output: required substrings, forbidden ones, optional regex.

Generic on purpose — a task should not need its own grader to check that an answer contains a
specific computed value, and "looks plausible" is not an acceptance criterion.
"""
import argparse
import os
import re
import sys

ap = argparse.ArgumentParser()
ap.add_argument("dir", nargs="?", default=".", help="workdir holding the captured output")
ap.add_argument("--file", default="model_output.txt")
ap.add_argument("--contains", action="append", default=[])
ap.add_argument("--forbid", action="append", default=[])
ap.add_argument("--regex", action="append", default=[])
a = ap.parse_args()

path = os.path.join(a.dir, a.file)
if not os.path.exists(path):
    print("no output captured")
    sys.exit(1)
text = open(path, errors="replace").read()
low = text.lower()
ok = True
for s in a.contains:
    hit = s.lower() in low
    print(f"contains {s!r:40} {'ok' if hit else 'MISSING'}")
    ok &= hit
for s in a.forbid:
    hit = s.lower() in low
    print(f"forbid   {s!r:40} {'PRESENT (bad)' if hit else 'ok'}")
    ok &= not hit
for rx in a.regex:
    m = re.search(rx, text)
    print(f"regex    {rx!r:40} {'matched' if m else 'NO MATCH'}")
    ok &= bool(m)
print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
