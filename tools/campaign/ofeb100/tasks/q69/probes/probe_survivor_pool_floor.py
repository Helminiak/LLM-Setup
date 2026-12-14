#!/usr/bin/env python3
"""Case-gap probe for q69: the survivor counterfactual must reuse the floored eligible pool.

Exact input under test (case `survivor_pool_floor`): floor 10, k 1, ID 1 volume 20 (non-terminal),
ID 2 volume 5 (terminal), used [2].

Prompt rules:
  * rank active IDs with volume >= floor  -> pool [1]; target = first k = [1]
  * restrict the eligible pool to terminal IDs BEFORE taking k -> [1] is not terminal, so the
    survivor counterfactual is [] (ID 2 is active and terminal but volume 5 < floor 10)
  * used [2] != target [1] and != survivors [] -> SELECTION, status REJECT

The wrong solution builds the survivor counterfactual from active terminal IDs without the floor,
so its counterfactual is [2] and it reports SURVIVOR. This probe runs both candidates through the
real grader (ofeb_harness.grade, the same path grader.py uses) and requires the wrong one to be
rejected with at least one failing assertion naming this case.

Usage: python3 -B probes/probe_survivor_pool_floor.py
Exit 0 only if the reference passes, the wrong solution passes every other case, and the wrong
solution is rejected on survivor_pool_floor.
"""
import json
import sys
import tempfile
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TASK.parents[1]))

from ofeb_harness import grade  # noqa: E402

CASE = "survivor_pool_floor"
WRONG = TASK / "mutants" / "m9_floorless_survivors.py"


def fenced(path):
    return "```python\n" + path.read_text().rstrip("\n") + "\n```\n"


def run(candidate):
    task = json.loads((TASK / "task.json").read_text())
    with tempfile.TemporaryDirectory(prefix="probe-q69-") as wd:
        Path(wd, "model_output.txt").write_text(fenced(candidate), encoding="utf-8")
        return grade(TASK, wd, None, "audit", imports=[], mode=task.get("execution", "repeat"))


def main():
    ok = True
    cases = {c["name"]: c for c in json.loads((TASK / "cases.json").read_text())["cases"]}

    ref = run(TASK / "reference.py")
    print("reference    :", ref["verdict"], "failed=%s" % (ref["failed"],))
    ok &= ref["verdict"] == "pass"

    alt = run(TASK / "alt_correct.py")
    print("alt_correct  :", alt["verdict"], "failed=%s" % (alt["failed"],))
    ok &= alt["verdict"] == "pass"

    wrong = run(WRONG)
    named = sorted({c for c, _ in wrong["failed"]})
    print("wrong (m9)   :", wrong["verdict"], "failure=%s" % (wrong["failure"],))
    print("failed cases :", named)
    ok &= wrong["verdict"] == "reject" and wrong["failure"] == "mismatch"
    if CASE not in named:
        print("PROBE FAIL: the wrong solution was not rejected by case %r" % CASE)
        ok = False
    if named != [CASE]:
        print("PROBE FAIL: the wrong solution must fail only on %r, got %s" % (CASE, named))
        ok = False

    # Row-level arithmetic: what each candidate reports for the exact case input.
    payload = json.loads((TASK / cases[CASE]["fixture"]).read_text())
    want = cases[CASE]["expected"]
    for label, path in (("reference", TASK / "reference.py"), ("wrong (m9)", WRONG)):
        ns = {}
        exec(compile(path.read_text(), str(path), "exec"), ns)
        got = ns["audit"](json.loads(json.dumps(payload)))
        print("%-12s ->" % label, json.dumps(got))
    ok &= want["rows"][0][1] == "SELECTION"

    print("PROBE:", "PASS" if ok else "FAIL",
          "- %s is rejected by case %r (expected %s, unfloored survivor counterfactual says SURVIVOR)"
          % (WRONG.name, CASE, cases[CASE]["expected"]["rows"][0][1]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
