#!/usr/bin/env python3
"""CPU-only standalone qualification of both new graders; retains no temp candidates.

Run from any directory; stdout is the reproducible self-test transcript.
The grader itself enforces its 15-second candidate execution bound.
"""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
CHECKS = HERE.parent
SUITE = CHECKS.parent / "suites" / "eng-analytic.jsonl"


def main():
    started = time.monotonic()
    tasks = [json.loads(line) for line in SUITE.read_text().splitlines()]
    assert [task["id"] for task in tasks] == ["eng07-numeric", "eng08-concurrency"]
    for task in tasks:
        assert set(task) == {"id", "category", "prompt", "max_tokens", "check"}
        assert set(task["check"]) == {"workdir", "write", "cmd", "timeout"}
        assert task["check"]["write"] == {"path": "model_output.txt"}
        assert task["check"]["timeout"] < 60
    print("suite: 2 independent tasks; schema PASS", flush=True)
    runs = 0

    def run(grader, label, source, want_pass):
        nonlocal runs
        with tempfile.TemporaryDirectory(prefix="eng analytic selftest ") as temporary:
            workspace = Path(temporary)
            if source is not None:
                (workspace / "model_output.txt").write_text(source, encoding="utf-8")
            tick = time.monotonic()
            result = subprocess.run([sys.executable, "-I", str(CHECKS / grader), str(workspace)],
                                    capture_output=True, text=True, timeout=25)
            elapsed = time.monotonic() - tick
            match = re.fullmatch(r"ENG0[78] SCORE: (\d+)/(\d+) (PASS|FAIL(?: \([^\n]*\))?)\n",
                                 result.stdout)
            assert match and not result.stderr, (label, result.stdout, result.stderr)
            score, total = map(int, match.group(1, 2))
            assert total >= 20
            assert (result.returncode == 0) == want_pass, (label, result.stdout)
            assert (score == total) == want_pass, (label, result.stdout)
            assert elapsed < 25
            if want_pass:
                module = workspace / ("eng07_candidate.py" if "eng07" in grader
                                      else "eng08_candidate.py")
                assert module.is_file(), "candidate module was not materialised"
            print(f"{label}: exit={result.returncode}; {result.stdout.strip()}; "
                  f"elapsed={elapsed:.3f}s", flush=True)
            runs += 1

    for prefix, grader in [("eng07", "eng07_numeric_grade.py"),
                           ("eng08", "eng08_concurrency_grade.py")]:
        reference = (HERE / f"{prefix}_reference.py").read_text()
        wrong = (HERE / f"{prefix}_wrong.py").read_text()
        run(grader, f"{prefix}/reference-fenced", f"```python\n{reference}\n```\n", True)
        run(grader, f"{prefix}/reference-unfenced", reference, True)
        run(grader, f"{prefix}/reference-crlf", f"```python\n{reference}\n```".replace("\n", "\r\n"), True)
        run(grader, f"{prefix}/deliberately-wrong", f"```python\n{wrong}\n```", False)
        run(grader, f"{prefix}/missing-output", None, False)
        run(grader, f"{prefix}/syntax-error", "def broken(:", False)
        run(grader, f"{prefix}/multiple-blocks", "```python\nx=1\n```\n```python\nx=2\n```", False)
        run(grader, f"{prefix}/extra-prose", f"Here is code\n```python\n{reference}\n```", False)
        run(grader, f"{prefix}/stdout-spoof", "print('ENG07 SCORE: 999/999 PASS')\nraise SystemExit(0)", False)
        run(grader, f"{prefix}/early-exit", "import os\nos._exit(0)", False)
    rounding_wrong = (HERE / "eng07_wrong_rounding.py").read_text()
    run("eng07_numeric_grade.py", "eng07/half-up-mutant", rounding_wrong, False)
    atomicity_wrong = (HERE / "eng08_wrong_atomicity.py").read_text()
    run("eng08_concurrency_grade.py", "eng08/ordering-fixed-atomicity-wrong",
        atomicity_wrong, False)
    reference = (HERE / "eng08_reference.py").read_text()
    run("eng08_concurrency_grade.py", "eng08/reference-rlock",
        reference.replace("threading.Lock()", "threading.RLock()"), True)
    nested = reference.replace("threading.Lock()", "threading.RLock()")
    nested = nested.replace("            self._seen.add(event_id)",
                            "            with self._lock:\n                self._seen.add(event_id)")
    run("eng08_concurrency_grade.py", "eng08/reference-nested-rlock", nested, True)
    # One bounded hang control proves that an import cannot bypass the wall limit.
    run("eng07_numeric_grade.py", "eng07/hang-timeout", "while True:\n    pass\n", False)
    print(f"SELFTEST PASS: {runs} grader invocations; elapsed={time.monotonic() - started:.3f}s",
          flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
