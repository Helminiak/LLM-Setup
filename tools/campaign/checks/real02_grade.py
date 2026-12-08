#!/usr/bin/env python3
"""Grade a candidate flow42_normalize.py against the REAL-02 hidden suite.

Extracts the fenced code block the model returned, writes it as flow42_normalize.py in the work
directory, runs the hidden suite with a fixed denominator, and exits 0 only at full marks.

The child's exit code is checked first: a suite that crashed or was edited cannot certify a
candidate even if a score-shaped string appears in its output. This closes the hole the independent
review found in the earlier wrappers (score text parsed from candidate-visible stdout, child rc
ignored).
"""
import os
import re
import subprocess
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
HIDDEN = os.path.join(_ROOT, "results", "dual-gpu-ab-2026-12-07", "eng", "REAL02", "hidden", "test_flow42_validate_hidden.py")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hidden_pin  # noqa: E402
HIDDEN = hidden_pin.require(HIDDEN)
EXPECTED = 13


def extract(text):
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    if blocks:
        return max(blocks, key=len)
    m = re.search(r"((?:from |import |#!|def |class ).*)", text, re.S)
    return m.group(1) if m else text


def main():
    ws = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    raw_path = os.path.join(ws, "model_output.txt")
    if not os.path.exists(raw_path):
        print("no model output captured")
        return 1
    open(os.path.join(ws, "flow42_normalize.py"), "w").write(extract(open(raw_path).read()))
    p = subprocess.run([sys.executable, HIDDEN], capture_output=True, text=True,
                       env=dict(os.environ, WORKER_WS=ws, PYTHONDONTWRITEBYTECODE="1"),
                       timeout=600)
    out, err = p.stdout, p.stderr
    if p.returncode != 0:
        # the suite itself reports a scored failure as rc=1 only when below full marks; a crash shows
        # up as a missing denominator and is refused below. Print enough to diagnose either way.
        print((out + err).strip()[-800:])
    else:
        print(out.strip()[-500:])
    m = re.search(r"(\d+)\s*/\s*(\d+)\s*assertions passed", out)
    passed = int(m.group(1)) if m else -1
    total = int(m.group(2)) if m else -1
    print(f"GRADE: {passed}/{total} (required {EXPECTED})")
    if total != EXPECTED:
        print("REFUSED: denominator not the pinned value — a crash or an edited suite, not a result")
        return 1
    return 0 if (passed == EXPECTED and p.returncode == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
