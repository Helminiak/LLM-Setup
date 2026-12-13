#!/usr/bin/env python3
"""Grade the second API result against fixed expectations."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import types
from collections.abc import Mapping

ROOT = Path(__file__).resolve().parent
API = "locate"
FENCE = re.compile(r"\s*```python[ \t]*\r?\n(.*?)\r?\n```[ \t]*\s*", re.DOTALL)


def install_access_guard():
    """Reject prohibited runtime I/O and allow standard-library imports."""
    violations = []
    stdlib = str(Path(os.__file__).resolve().parent) + os.sep

    def deny(event):
        violations.append(event)
        raise PermissionError(event)

    class UnavailableEnvironment(Mapping):
        def __getitem__(self, key):
            deny("environment access")

        def __iter__(self):
            deny("environment access")

        def __len__(self):
            deny("environment access")

    def audit(event, args):
        if event in ("open", "os.listdir"):
            path = args[0]
            frame = sys._getframe(1)
            importing = frame.f_globals.get("__name__") in {
                "_frozen_importlib_external", "importlib._bootstrap_external",
            }
            reading = event == "os.listdir" or not args[2] & (
                os.O_WRONLY | os.O_RDWR | os.O_CREAT
            )
            if (
                importing and reading and isinstance(path, (str, bytes))
                and os.path.abspath(os.fsdecode(path)).startswith(stdlib)
            ):
                return
            deny(event)
        if event.startswith(("os.", "socket.", "subprocess.", "ctypes.", "shutil.", "pty.")):
            deny(event)

    # These metadata probes do not emit Python audit events.
    def block_metadata(*args, **kwargs):
        deny("filesystem metadata access")

    for name in ("stat", "lstat", "fstat", "access", "readlink"):
        setattr(os, name, block_metadata)
    for name in ("stat", "lstat", "readlink"):
        setattr(Path, name, block_metadata)

    # Replace the mappings without reading the worker environment.
    unavailable = UnavailableEnvironment()
    setattr(os, "environ", unavailable)
    setattr(os, "environb", unavailable)
    sys.addaudithook(audit)
    return violations


def native_json(value):
    if type(value) is list:
        return all(native_json(item) for item in value)
    if type(value) is dict:
        return all(type(key) is str and native_json(item) for key, item in value.items())
    return type(value) in (str, int, type(None))


def same_value(actual, expected):
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        return actual.keys() == expected.keys() and all(
            same_value(actual[key], value) for key, value in expected.items()
        )
    if type(expected) is list:
        return len(actual) == len(expected) and all(
            same_value(item, target) for item, target in zip(actual, expected)
        )
    return actual == expected


def worker(module_path):
    inputs = json.load(sys.stdin)
    source = Path(module_path).read_text(encoding="utf-8")
    code = compile(source, module_path, "exec")
    module = types.ModuleType("candidate")
    module.__file__ = module_path
    sys.modules[module.__name__] = module
    output = sys.stdout
    violations = install_access_guard()
    responses = []

    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        exec(code, module.__dict__)
        solve = getattr(module, API)
        if violations:
            raise PermissionError(violations[0])
        for payload in inputs:
            try:
                solve(copy.deepcopy(payload))
                result = solve(copy.deepcopy(payload))
                if not native_json(result):
                    responses.append({"error": "return value has non-contract types"})
                else:
                    responses.append({"result": copy.deepcopy(result)})
            except Exception as error:
                responses.append({"error": type(error).__name__})
            if violations:
                responses[-1] = {"error": "prohibited access: " + violations[0]}
                violations.clear()
    json.dump(responses, output)
    return 0


def grade(workdir):
    artifact = (workdir / "model_output.txt").read_text(encoding="utf-8")
    match = FENCE.fullmatch(artifact)
    if match is None or re.search(r"(?m)^```[^\r\n]*$", match[1]):
        print("FAIL artifact must be one python fence")
        return 1

    cases = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))["cases"]
    fixtures = {}
    for filename in {case["fixture"] for case in cases}:
        fixtures[filename] = json.loads((ROOT / filename).read_text(encoding="utf-8"))
    inputs = [fixtures[case["fixture"]][case["name"]] for case in cases]

    with tempfile.TemporaryDirectory(prefix="ofeb-candidate-") as scratch:
        module_path = Path(scratch) / "candidate.py"
        module_path.write_text(match[1], encoding="utf-8")
        run = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--worker", str(module_path)],
            cwd=scratch, env={}, input=json.dumps(inputs), capture_output=True, text=True, timeout=290,
        )

    if run.returncode:
        print("FAIL candidate subprocess exited with code", run.returncode)
        return 1
    responses = json.loads(run.stdout)
    if len(responses) != len(cases):
        print("FAIL candidate subprocess returned an incomplete result set")
        return 1

    passed = True
    for case, response in zip(cases, responses):
        error = response.get("error")
        ok = error is None and same_value(response["result"], case["expected"])
        detail = "" if ok else " " + str(error or {
            "expected": case["expected"], "returned": response.get("result"),
        })
        print("PASS" if ok else "FAIL", case["name"] + detail)
        passed = passed and ok
    return int(not passed)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        return worker(sys.argv[2])
    try:
        return grade(Path(sys.argv[1]))
    except (OSError, ValueError, IndexError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        print("FAIL grading could not complete:", type(error).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
