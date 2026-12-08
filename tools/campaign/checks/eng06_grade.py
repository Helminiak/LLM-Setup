#!/usr/bin/env python3
"""Grade a candidate analyse_endurance.py against the ENG06 hidden suite.

The prompt asks for a fix to a real analyser taken from this repository's history. Models wrap code
in fences; this strips them, writes the candidate, runs the hidden suite with a fixed denominator,
and exits 0 only at full marks.
"""
import os
import re
import subprocess
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
HIDDEN = os.path.join(_ROOT, "results", "dual-gpu-ab-2026-12-07", "eng", "ENG06", "hidden", "test_analyse_hidden.py")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hidden_pin  # noqa: E402
HIDDEN = hidden_pin.require(HIDDEN)
EXPECTED = 11


def extract(text):
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    if blocks:
        return max(blocks, key=len)
    m = re.search(r"((?:from |import |def |class ).*)", text, re.S)
    return m.group(1) if m else text


def main():
    ws = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    raw = os.path.join(ws, "model_output.txt")
    if not os.path.exists(raw):
        print("no model output captured")
        return 1
    open(os.path.join(ws, "analyse_endurance.py"), "w").write(extract(open(raw).read()))
    p = subprocess.run([sys.executable, HIDDEN], capture_output=True, text=True,
                       env=dict(os.environ, WORKER_WS=ws, PYTHONDONTWRITEBYTECODE="1"),
                       timeout=300)
    out = p.stdout + p.stderr
    print(out.strip()[-700:])
    # the last summary line, plus the suite's exit code: candidate stdout is mixed into this output
    matches = re.findall(r"(\d+)\s*/\s*(\d+) assertions passed", out)
    passed, total = (int(matches[-1][0]), int(matches[-1][1])) if matches else (-1, EXPECTED)
    print(f"GRADE: {passed}/{total} (required {EXPECTED})")
    if p.returncode != 0:
        print(f"REFUSED: the hidden suite exited {p.returncode}; candidate output cannot certify a run")
        return 1
    if total != EXPECTED:
        print("REFUSED: denominator changed — a crash or an edited suite, not a result")
        return 1
    return 0 if passed == EXPECTED else 1


if __name__ == "__main__":
    sys.exit(main())
