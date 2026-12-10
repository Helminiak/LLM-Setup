#!/usr/bin/env python3
"""Generate a deterministic long-context engineering fixture.

40 chained modules, a spec table, and tests. One module (index 27) applies the wrong
addend, so the test fails until the model finds the mismatch by comparing code to spec.
"""
import os
import random

ROOT = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/macctx/magctx"
N = 40
M = 1000003

random.seed(1017)
params = [(random.randint(3, 97), random.randint(1, 500)) for _ in range(N)]
BUG = 27

os.makedirs(os.path.join(ROOT, "pkg"), exist_ok=True)
os.makedirs(os.path.join(ROOT, "tests"), exist_ok=True)

FILLER = [
    "This module is part of the deterministic pipeline used by the platform team.",
    "It has no side effects and no external dependencies; keep it that way.",
    "Changes here require a matching update to SPEC.md and the pipeline test.",
    "The transform is intentionally simple so that failures are attributable.",
    "Do not reorder the steps; downstream modules import the previous one by name.",
    "All arithmetic is modulo M to keep values inside a fixed 32-bit range.",
]

for i in range(N):
    a, b = params[i]
    if i == BUG:
        b = b + 1
    prev = "BASE" if i == 0 else "step_%02d" % (i - 1)
    lines = [
        '"""Pipeline step %02d.' % i,
        "",
        *["" + f for _ in range(4) for f in FILLER],
        '"""',
        "",
        "from . import %s" % prev if i else "BASE = 1000",
        "",
        "M = %d" % M,
        "A = %d" % a,
        "B = %d" % b,
        "",
        "",
        "def run(x: int) -> int:",
        '    """Apply step %02d to x."""' % i,
        "    y = (x * A + B) % M",
        "    return y",
        "",
        "",
        "def expected(x: int) -> int:",
        "    return (x * A + B) % M",
        "",
    ]
    open(os.path.join(ROOT, "pkg", "step_%02d.py" % i), "w").write("\n".join(lines))

open(os.path.join(ROOT, "pkg", "__init__.py"), "w").write("")
open(os.path.join(ROOT, "tests", "__init__.py"), "w").write("")

pipeline = ['"""Run the full chain."""', ""]
for i in range(N):
    pipeline.append("from . import step_%02d" % i)
pipeline = ['"""Run the full chain."""', ""]
for i in range(N):
    pipeline.append("from . import step_%02d" % i)
pipeline += ["", "", "def run_to(x: int, k: int) -> int:",
             "    for i in range(k):",
             '        x = globals()["step_%02d" % i].run(x)',
             "    return x", "", "", "def run(x: int) -> int:",
             "    return run_to(x, %d)" % N, ""]
open(os.path.join(ROOT, "pkg", "pipeline.py"), "w").write("\n".join(pipeline))

spec = ["# Pipeline specification", "",
        "Each step computes `(x * A + B) mod 1000003`. The table is authoritative.", "",
        "| step | A | B |", "|---|---|---|"]
for i, (a, b) in enumerate(params):
    spec.append("| %02d | %d | %d |" % (i, a, b))
spec += ["", "The bug, if any, is a code/spec mismatch in exactly one step.", ""]
open(os.path.join(ROOT, "SPEC.md"), "w").write("\n".join(spec))

# expected values from the correct chain
x = 1000
mids = {}
for i, (a, b) in enumerate(params):
    x = (x * a + b) % M
    mids[i] = x
final = x

open(os.path.join(ROOT, "tests", "test_pipeline.py"), "w").write(
    "import unittest\nfrom pkg import pipeline\n\n"
    "class T(unittest.TestCase):\n"
    "    def test_mid(self):\n        self.assertEqual(%d, pipeline.run_to(1000, 21))\n"
    "    def test_final(self):\n        self.assertEqual(%d, pipeline.run(1000))\n\n"
    "if __name__ == '__main__':\n    unittest.main()\n" % (mids[20], final))
print("root", ROOT, "final", final, "mid20", mids[20])
