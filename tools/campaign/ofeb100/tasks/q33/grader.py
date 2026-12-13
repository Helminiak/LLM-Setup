#!/usr/bin/env python3
"""Read a fenced answer, then grade returned values in a time-limited child."""
import builtins
from contextlib import redirect_stderr, redirect_stdout
import importlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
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

TASK_DIR = Path(__file__).resolve().parent
API = "assess_portfolio"
PURE_MODULES = frozenset("""
bisect collections copy dataclasses decimal enum fractions functools heapq
itertools json math operator re statistics typing
""".split())
FENCE = re.compile(r"```python[ \t]*\n(.+?)\n```", re.DOTALL)
BLOCKED_AUDIT_PREFIXES = (
    "os.", "pathlib.", "socket.", "subprocess.", "ctypes.", "urllib.", "pty.", "mmap.",
)


def equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            equal(actual[key], value) for key, value in expected.items()
        )
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            equal(left, right) for left, right in zip(actual, expected)
        )
    return actual == expected


def worker(candidate_file):
    cases = json.loads((TASK_DIR / "cases.json").read_text())["cases"]
    fixtures = json.loads((TASK_DIR / "fixtures" / "scenarios.json").read_text())
    code = compile(candidate_file.read_text(), str(candidate_file), "exec")

    # Preload computational imports before restricting candidate I/O.
    for name in sorted(PURE_MODULES):
        importlib.import_module(name)
    importlib.import_module("collections.abc")

    effects = []

    def deny(description):
        effects.append(description)
        raise PermissionError("candidate side effect")

    def audit(event, _args):
        if event == "open" or event.startswith(BLOCKED_AUDIT_PREFIXES):
            deny(event)

    def pure_import(name, globals=None, locals=None, fromlist=(), level=0):
        root, _, suffix = name.partition(".")
        if level or root not in PURE_MODULES or (suffix and name != "collections.abc"):
            deny("import")
        return builtins.__import__(name, globals, locals, fromlist, level)

    module = ModuleType("candidate")
    module.__file__ = str(candidate_file)
    module.__dict__["__builtins__"] = {**vars(builtins), "__import__": pure_import}
    sys.modules[module.__name__] = module

    # Discard candidate logging while keeping the grader's case output separate.
    with open("/dev/null", "w") as quiet:
        sys.addaudithook(audit)
        try:
            with redirect_stdout(quiet), redirect_stderr(quiet):
                exec(code, vars(module))
                api = getattr(module, API)
        except BaseException as error:
            print(f"FAIL module load ({type(error).__name__})")
            return 1

        failures = 0
        for row in cases:
            name = row["name"]
            encoded = json.dumps(fixtures[row["fixture"]])
            try:
                with redirect_stdout(quiet), redirect_stderr(quiet):
                    api(json.loads(encoded))
                    result = api(json.loads(encoded))
                passed = not effects and equal(result, row["expected"])
                detail = " (prohibited side effect)" if effects else ""
            except BaseException as error:
                passed = False
                detail = f" ({type(error).__name__})"
            print(f"{'PASS' if passed else 'FAIL'} {name}{detail}")
            failures += int(not passed)
    return int(bool(failures))


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        return worker(Path(sys.argv[2]))
    if len(sys.argv) != 2:
        return 2
    workdir = Path(sys.argv[1]).resolve()
    try:
        body = (workdir / "model_output.txt").read_text().strip()
    except (OSError, UnicodeError):
        print("FAIL missing or unreadable model_output.txt")
        return 1
    block = FENCE.fullmatch(body)
    if not block or re.search(r"(?m)^\s*```", block[1]):
        print("FAIL expected one fenced python block")
        return 1
    with tempfile.TemporaryDirectory(prefix="ofeb-candidate-") as scratch:
        candidate = Path(scratch) / "candidate.py"
        candidate.write_text(block[1] + "\n")
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-S", __file__, "--worker", str(candidate)],
                cwd=scratch, env={}, timeout=12, check=False,
            )
        except subprocess.TimeoutExpired:
            print("FAIL candidate execution timed out")
            return 1
    return result.returncode if result.returncode in (0, 1) else 1


if __name__ == "__main__":
    raise SystemExit(main())
