#!/usr/bin/env python3
"""Import the candidate's round_half_even and assert the contract, including exact ties.

Ties are the point: an implementation that rounds up on any fraction passes every non-tie case,
so a suite without them cannot tell HALF-EVEN from HALF-UP.
"""
import importlib.util
import os
import re
import sys

ws = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
raw = os.path.join(ws, "model_output.txt")
if not os.path.exists(raw):
    print("no output captured")
    sys.exit(1)
text = open(raw, errors="replace").read()
blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
code = max(blocks, key=len) if blocks else text
if "def round_half_even" not in code:
    m = re.search(r"((?:from |import ).*)", text, re.S)
    code = m.group(1) if m else text
src = os.path.join(ws, "candidate.py")
open(src, "w").write(code)

spec = importlib.util.spec_from_file_location("candidate", src)
if spec is None or spec.loader is None:
    print("cannot build an import spec for the candidate")
    sys.exit(1)
mod = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(mod)
except Exception as e:
    print(f"import failed: {e.__class__.__name__}: {e}")
    sys.exit(1)

cases = [
    ((100.00005, 4), "100.0000"),   # exact tie, rounds to even (0)
    ((100.00015, 4), "100.0002"),   # exact tie, rounds to even (2)
    ((2.5, 0), "2"),                # integer tie to even
    ((3.5, 0), "4"),
    ((1.23455, 4), "1.2346"),       # not a tie: above half rounds up
    ((1.23445, 4), "1.2344"),       # not a tie: below half rounds down
    ((-2.5, 0), "-2"),
    ((0.0, 2), "0.00"),
]
fails = 0
for (val, places), want in cases:
    try:
        got = mod.round_half_even(val, places)
    except Exception as e:
        got = f"{e.__class__.__name__}: {e}"
    got_s = str(got)
    got_norm = f"{float(got):.{places}f}" if isinstance(got, (int, float)) else got_s
    good = got_norm == want
    fails += 0 if good else 1
    print(f"round_half_even({val!r}, {places}) -> {got_norm!r} want {want!r} {'ok' if good else 'WRONG'}")
print(f"RESULT: {len(cases)-fails}/{len(cases)}")
sys.exit(0 if fails == 0 else 1)
