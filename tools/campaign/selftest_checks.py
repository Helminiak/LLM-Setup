#!/usr/bin/env python3
"""Prove the acceptance checks discriminate before trusting any score they produce.

For each grader: feed it a known-correct answer and a known-wrong answer, and require PASS then
FAIL. A grader that passes both is measuring nothing, and a campaign ranked on it would be
ranking noise.
"""
import os
import shutil
import shlex
from functools import partial
import subprocess
import sys

from selftest_support import ENG, TOOLS, Harness

CHECKS = str(TOOLS / "checks")
ENG05 = str(ENG / "ENG05")

NUM_GOOD = '''
from decimal import Decimal, ROUND_HALF_EVEN
def round_half_even(value, places):
    q = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(q, rounding=ROUND_HALF_EVEN))
'''
NUM_BAD = '''
from decimal import Decimal, ROUND_HALF_UP
def round_half_even(value, places):
    q = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(q, rounding=ROUND_HALF_UP))
'''
SER_GOOD = '''
import json
def canonical(records):
    for r in records:
        for k in r:
            if k.startswith("_"):
                raise ValueError("underscore key")
    return json.dumps(records, sort_keys=True, separators=(",", ":"), allow_nan=False)
'''
SER_BAD = '''
import json
def canonical(records):
    return json.dumps(records, sort_keys=True)
'''
TEXT_GOOD = "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 25.7\nFIRST_FAIL_UTC: 06:12:44Z\n"
TEXT_BAD = "LEASE: lz-7f3a2b\nPEAK_SWAP_GIB: 19.3\nFIRST_FAIL_UTC: 06:12:44Z\n"


def run_command(cmd, cwd):
    argv = shlex.split(cmd)
    argv[0] = sys.executable
    p = subprocess.run(argv, shell=False, cwd=cwd, capture_output=True, text=True, timeout=600)
    return p.returncode, (p.stdout + p.stderr)


def run_case(ws, name, files, cmd, want_rc):
    d = os.path.join(ws, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    for fn, body in files.items():
        open(os.path.join(d, fn), "w").write(body)
    rc, out = run_command(cmd, d)
    ok = rc == want_rc
    tail = [l for l in out.strip().splitlines() if l.startswith(("RESULT", "GRADE", "REFUSED"))]
    print(f"{name:<28} rc={rc} want={want_rc} {'ok' if ok else 'MISMATCH'}  {' | '.join(tail[-2:])}")
    return ok


def run(harness):
    case = partial(run_case, str(harness.path / "checks"))
    ref = open(os.path.join(ENG05, "hidden/reference_ledger.py")).read()
    deliv = open(os.path.join(ENG05, "hidden/delivered_ledger.py")).read()
    results = []
    # 1-2: ENG05 grader, fenced output as a model would produce it
    results.append(case("eng05-reference", {"model_output.txt": f"```python\n{ref}\n```"},
                        f'python3 "{CHECKS}/eng05_grade.py" .', 0))
    results.append(case("eng05-delivered-buggy", {"model_output.txt": f"```python\n{deliv}\n```"},
                        f'python3 "{CHECKS}/eng05_grade.py" .', 1))
    # ENG06: real backlog code. reference passes, the delivered buggy analyser must not.
    eng6_ref = open(ENG / "ENG06/hidden/reference_analyse.py").read()
    eng6_del = open(ENG / "ENG06/analyse_endurance.py").read()
    results.append(case("eng06-reference", {"model_output.txt": f"```python\n{eng6_ref}\n```"},
                        f'python3 "{CHECKS}/eng06_grade.py" .', 0))
    results.append(case("eng06-delivered-buggy", {"model_output.txt": f"```python\n{eng6_del}\n```"},
                        f'python3 "{CHECKS}/eng06_grade.py" .', 1))

    # 3-4: numeric grader
    results.append(case("numeric-halfeven", {"model_output.txt": f"```python\n{NUM_GOOD}\n```"},
                        f'python3 "{CHECKS}/numeric_check.py" .', 0))
    results.append(case("numeric-halfup-should-fail",
                        {"model_output.txt": f"```python\n{NUM_BAD}\n```"},
                        f'python3 "{CHECKS}/numeric_check.py" .', 1))
    # 5-6: serialization grader
    results.append(case("serialize-strict", {"model_output.txt": f"```python\n{SER_GOOD}\n```"},
                        f'python3 "{CHECKS}/serialize_check.py" .', 0))
    results.append(case("serialize-default-dumps",
                        {"model_output.txt": f"```python\n{SER_BAD}\n```"},
                        f'python3 "{CHECKS}/serialize_check.py" .', 1))
    # 7-8: retrieval grader
    results.append(case("retrieval-correct", {"model_output.txt": TEXT_GOOD},
                        f"python3 \"{CHECKS}/check_text.py\" . --regex '(?im)^LEASE: *lz-7f3a2b\\s*$' "
                        f"--regex '(?im)^PEAK_SWAP_GIB: *25\\.7\\s*$' "
                        f"--regex '(?im)^FIRST_FAIL_UTC: *06:12:44Z\\s*$'", 0))
    results.append(case("retrieval-wrong-number", {"model_output.txt": TEXT_BAD},
                        f"python3 \"{CHECKS}/check_text.py\" . --regex '(?im)^LEASE: *lz-7f3a2b\\s*$' "
                        f"--regex '(?im)^PEAK_SWAP_GIB: *25\\.7\\s*$' "
                        f"--regex '(?im)^FIRST_FAIL_UTC: *06:12:44Z\\s*$'", 1))
    print()
    if all(results):
        print(f"RESULT: PASS — all {len(results)} graders accept the correct answer and reject the wrong one")
        return 0
    print(f"RESULT: FAIL — {results.count(False)} of {len(results)} grader controls wrong")
    return 1


def main():
    with Harness() as harness:
        return run(harness)


if __name__ == "__main__":
    sys.exit(main())
