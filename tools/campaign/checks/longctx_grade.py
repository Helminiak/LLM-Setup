#!/usr/bin/env python3
"""Grade the longctx-retrieval task: exactly three `LABEL: value` lines, nothing else.

The first version graded three independent multiline searches, which had two defects:

  * it rejected correct renderings of the same value (`2026-11-30T06:12:44Z` for `06:12:44Z`,
    `25.7 GiB` for `25.7`), so the arm-to-arm spread was a formatting lottery rather than retrieval;
  * it accepted a contradictory answer — three correct lines followed by `LEASE: lz-7f3a2c`,
    `PEAK_SWAP_GIB: 12.8`, `FIRST_FAIL_UTC: 06:14Z` still passed, because each search was independent.

This grader fixes both: it splits the answer into lines, requires exactly three, requires each label
exactly once, and then checks the value against every acceptable rendering of the log's own text.

    python3 longctx_grade.py <workdir>        # reads <workdir>/model_output.txt
"""
import os
import re
import sys

# value -> accepted renderings; the log states these verbatim, so anything else is wrong
EXPECT = {
    "LEASE": r"lz-7f3a2b",
    "PEAK_SWAP_GIB": r"25\.7(?:\s*GiB)?",
    "FIRST_FAIL_UTC": r"(?:2026-11-30T)?06:12:44Z",
}
LINE = re.compile(r"^(LEASE|PEAK_SWAP_GIB|FIRST_FAIL_UTC):[ \t]*(.+?)[ \t]*$")


def grade(text):
    """Return (passed, report). Deterministic and order-insensitive, but strict about line count."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) != 3:
        return False, f"expected exactly 3 non-empty lines, got {len(lines)}: {lines[:6]}"
    seen = {}
    for ln in lines:
        m = LINE.match(ln)
        if not m:
            return False, f"line is not 'LABEL: value': {ln!r}"
        label, value = m.group(1), m.group(2)
        if label in seen:
            return False, f"label {label} appears more than once"
        seen[label] = value
    missing = set(EXPECT) - set(seen)
    if missing:
        return False, f"missing label(s): {sorted(missing)}"
    for label, pattern in EXPECT.items():
        if not re.fullmatch(pattern, seen[label]):
            return False, f"{label}: {seen[label]!r} is not the log's value"
    return True, "all three values match the log"


def main():
    ws = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    path = os.path.join(ws, "model_output.txt")
    if not os.path.exists(path):
        print("no model output captured")
        return 1
    passed, report = grade(open(path).read())
    print(report)
    print("RESULT: " + ("PASS" if passed else "FAIL"))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
