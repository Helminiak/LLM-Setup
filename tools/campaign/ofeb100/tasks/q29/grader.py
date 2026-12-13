#!/usr/bin/env python3
"""Grade the public API against literal fixture outcomes in an isolated child process."""

import builtins
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import importlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import ModuleType


def _guard(fn):
    """A candidate that calls SystemExit(0) used to end the grader process with exit status 0,
    which any harness reading only the exit code reports as a pass. Catch it here and turn it into
    an assertion failure, and do the same for a module that exits while being imported."""
    def wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except SystemExit as exc:
            raise AssertionError("candidate called SystemExit(%r)" % (exc.code,))
        except KeyboardInterrupt:
            raise AssertionError("candidate called KeyboardInterrupt")
    return wrapped


HERE = Path(__file__).resolve().parent
API = "reconcile"
LIBRARIES = {
    "collections", "dataclasses", "fractions", "functools",
    "itertools", "math", "operator", "typing",
}


def matches(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            matches(actual[key], value) for key, value in expected.items()
        )
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            matches(value, target) for value, target in zip(actual, expected)
        )
    return actual == expected


class DiscardOutput:
    def write(self, value):
        return len(value)

    def flush(self):
        pass


def test_candidate(path):
    inputs = json.loads((HERE / "fixtures" / "scenarios.json").read_text())
    cases = json.loads((HERE / "cases.json").read_text())["cases"]
    source = compile(path.read_text(), str(path), "exec")
    for library in sorted(LIBRARIES):
        importlib.import_module(library)

    denied = []

    def reject(event):
        denied.append(event)
        raise PermissionError(event)

    def limit_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level or name not in LIBRARIES:
            reject("candidate import")
        return builtins.__import__(name, globals, locals, fromlist, level)

    def audit(event, args):
        if event == "open" or event.startswith(
            ("os.", "socket.", "subprocess.", "ctypes.", "_winapi.", "shutil.")
        ):
            reject(event)

    sys.addaudithook(audit)
    candidate = ModuleType("ofeb_candidate")
    candidate.__dict__["__builtins__"] = dict(vars(builtins), __import__=limit_import)
    sys.modules[candidate.__name__] = candidate
    sink = DiscardOutput()
    try:
        with redirect_stdout(sink), redirect_stderr(sink):
            exec(source, vars(candidate))
            run = getattr(candidate, API)
    except BaseException as error:
        print(f"FAIL loading {API} ({type(error).__name__})")
        return 1

    all_pass = True
    for case in cases:
        name = case["name"]
        payload = inputs[case["input"]]
        expected = case["expected"]
        try:
            with redirect_stdout(sink), redirect_stderr(sink):
                try:
                    run(deepcopy(payload))
                except Exception:
                    pass
                result = run(deepcopy(payload))
                passed = not denied and matches(result, expected)
        except BaseException:
            passed = False
        print(f"{'PASS' if passed else 'FAIL'} {name}")
        if not passed:
            all_pass = False
    return 0 if all_pass else 1


def grade(workdir):
    answer = (workdir / "model_output.txt").read_text(encoding="utf-8")
    block = re.fullmatch(r"\s*```python[ \t]*\r?\n(.*?)\r?\n```[ \t]*\s*", answer, re.DOTALL)
    if block is None or re.search(r"(?m)^\s*```", block[1]):
        print("FAIL expected exactly one fenced Python block")
        return 1

    with TemporaryDirectory(dir=workdir) as sandbox:
        candidate = Path(sandbox) / "candidate.py"
        candidate.write_text(block[1] + "\n", encoding="utf-8")
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-B", str(HERE / "grader.py"), "--child", str(candidate)],
                cwd=sandbox,
                env={},
                capture_output=True,
                text=True,
                timeout=20,
            )
        except subprocess.TimeoutExpired:
            print("FAIL candidate timed out")
            return 1
        print(result.stdout, end="")
        if result.returncode and not result.stdout:
            print("FAIL candidate subprocess")
        return 0 if result.returncode == 0 else 1


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        try:
            sys.exit(test_candidate(Path(sys.argv[2])))
        except (OSError, SyntaxError):
            print("FAIL unreadable or invalid Python artifact")
            sys.exit(1)
    if len(sys.argv) != 2:
        sys.exit("usage: grader.py WORKDIR")
    try:
        sys.exit(grade(Path(sys.argv[1]).resolve()))
    except (OSError, UnicodeError):
        print("FAIL unreadable model_output.txt")
        sys.exit(1)
