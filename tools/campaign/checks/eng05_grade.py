#!/usr/bin/env python3
"""Grade a model's ledger.py against the ENG05 hidden suite.

The task prompt asks for a file; models wrap code in fences and add prose. This strips fences,
writes the candidate next to the hidden tests, runs them with a fixed denominator, and exits 0
only at full marks. A crash is not a smaller test count.

Usage (from the runner's check command):  python3 eng05_grade.py <workdir>
"""
import os
import re
import subprocess
import sys

# Resolve the hidden suite relative to this file so the grader works from any checkout, not only
# the clone it was written in (ENG05_HIDDEN overrides for a relocated evidence tree).
_DEFAULT_HIDDEN = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "results", "dual-gpu-ab-2026-12-07", "eng", "ENG05", "hidden", "test_ledger_hidden.py")
HIDDEN = os.environ.get("ENG05_HIDDEN", _DEFAULT_HIDDEN)
EXPECTED = 28


def extract(text):
    """Prefer the largest fenced block; otherwise take everything from the first 'import'."""
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    if blocks:
        return max(blocks, key=len)
    m = re.search(r"((?:from |import |class |def ).*)", text, re.S)
    return m.group(1) if m else text


def main():
    # resolve absolutely: the hidden test runs from its own directory, so a relative WORKER_WS
    # would point at the directory holding the buggy delivered file instead of the candidate
    ws = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    raw = os.path.join(ws, "model_output.txt")
    if not os.path.exists(raw):
        print("no model output captured")
        return 1
    code = extract(open(raw).read())
    with open(os.path.join(ws, "ledger.py"), "w") as f:
        f.write(code)
    env = dict(os.environ, WORKER_WS=ws, PYTHONDONTWRITEBYTECODE="1")
    if not os.path.exists(os.path.join(ws, "ledger.py")):
        print(f"grading refused: no candidate at {ws}/ledger.py")
        return 1
    p = subprocess.run([sys.executable, HIDDEN], cwd=os.path.dirname(HIDDEN),
                       capture_output=True, text=True, env=env, timeout=300)
    out = p.stdout + p.stderr
    print(out.strip()[-800:])
    m = re.search(r"(\d+)\s*/\s*(\d+)", out)
    passed = int(m.group(1)) if m else -1
    total = int(m.group(2)) if m else EXPECTED
    print(f"GRADE: {passed}/{total} (required {EXPECTED})")
    if total != EXPECTED:
        print("REFUSED: denominator changed — a crash or an edited suite, not a result")
        return 1
    return 0 if passed == EXPECTED else 1


if __name__ == "__main__":
    sys.exit(main())
