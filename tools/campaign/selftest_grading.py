#!/usr/bin/env python3
"""Regression tests for the grade/summary split that keeps infrastructure out of model results.

Run: /usr/bin/python3 tools/campaign/selftest_grading.py

Each case below is a defect that was found by review and would otherwise come back:
  * a refused grading scored as a model rejection (five arms invalidated that way);
  * a hanging candidate classified as infrastructure, hiding a model that never terminates;
  * a candidate impersonating a refusal through its own exit status;
  * unchecked rows dragging a rate or a cost figure down;
  * preflight gating a grader that needs no hidden suite, or missing one that does.
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runner  # noqa: E402

FAILS = []


def check(name, cond, detail=None):
    if cond:
        print(f"ok    {name}")
    else:
        FAILS.append(name)
        print(f"FAIL  {name}  {detail if detail is not None else ''}")


def grade(cmd, text, timeout=60):
    wd = tempfile.mkdtemp(prefix="grade-")
    try:
        return runner.grade({"workdir": wd, "write": {"path": "model_output.txt"},
                             "cmd": cmd, "timeout": timeout}, text=text)
    finally:
        shutil.rmtree(wd, ignore_errors=True)


def main():
    # 1. a wrong answer is a rejection; the grader ran, the candidate failed
    out = grade('python3 "${CAMPAIGN_CHECKS:?}/eng07_numeric_grade.py" .', "pass")
    check("wrong answer -> rejected", out["outcome"] == "rejected" and out["accepted"] is False, out)

    # 2. a candidate that hangs is the candidate's failure, not unavailable infrastructure
    out = grade('python3 "${CAMPAIGN_CHECKS:?}/eng07_numeric_grade.py" .',
                "while True:\n    pass\n", timeout=1)
    check("hanging candidate -> rejected (timeout)",
          out["outcome"] == "rejected" and "TIMEOUT" in (out["check_tail"] or [""])[0].upper(), out)

    # 3. a candidate cannot impersonate a refusal through its exit status
    out = grade('python3 "${CAMPAIGN_CHECKS:?}/eng07_numeric_grade.py" .',
                "import sys\ndef round_half_even(v, p):\n    sys.exit(78)\n")
    check("candidate exit(78) -> rejected", out["outcome"] == "rejected", out)

    # 4. a suite-dependent grader with the suite absent is infrastructure, decided before the grader
    ok, why = runner.suite_preflight({"cmd": 'python3 "${CAMPAIGN_CHECKS:?}/eng05_grade.py" .'})
    have_suite = os.path.exists(os.path.join(
        runner._repo_root(), runner.SUITE_REQUIREMENTS["eng05_grade.py"]))
    check("missing suite -> infra_invalid", (ok is True) if have_suite else (ok is False and why), why)

    # 5. a grader that needs no suite is never gated, even if the command mentions one
    ok, why = runner.suite_preflight(
        {"cmd": 'python3 "${CAMPAIGN_CHECKS:?}/numeric_check.py" eng05_grade.py'})
    check("numeric grader not gated", ok is True, why)

    # 6. populations: unchecked rows enter no rate and no cost
    rows = [{"ok": True, "accepted": True, "outcome": "accepted", "wall_ms": 1,
             "completion_tokens": 10, "truncated": False},
            {"ok": True, "accepted": False, "outcome": "rejected", "wall_ms": 1,
             "completion_tokens": 20, "truncated": False},
            {"ok": True, "accepted": None, "outcome": "infra_invalid", "wall_ms": 1,
             "completion_tokens": 900, "truncated": False},
            {"ok": True, "accepted": None, "outcome": "unchecked", "wall_ms": 1,
             "completion_tokens": 40, "truncated": False}]
    s = runner.summarise(rows, "t")
    check("unchecked excluded from rate and cost",
          (s["attempted_acceptance"], s["first_pass_rate"], s["tokens_per_accepted"], s["unchecked"])
          == (2, 0.5, 30.0, 1), s)

    # 7. every suite-dependent grader is mapped, and the map points inside the checkout
    root = runner._repo_root()
    for grader, rel in runner.SUITE_REQUIREMENTS.items():
        check(f"{grader} maps inside the checkout",
              os.path.normpath(os.path.join(root, rel)).startswith(root + os.sep), rel)

    print()
    if FAILS:
        print(f"RESULT: FAIL — {len(FAILS)} case(s): {', '.join(FAILS)}")
        return 1
    print("RESULT: PASS — grading split, preflight coverage and populations all behave")
    return 0


if __name__ == "__main__":
    sys.exit(main())
