#!/usr/bin/env python3
"""Grade a single fenced Python module against fixed synthetic outcomes."""

import ast
import bisect
import builtins
import collections
import contextlib
import dataclasses
import enum
import functools
import heapq
import importlib.util
import inspect
import io
import itertools
import json
import operator
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import types
import math
import typing
import copy
import __future__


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


PROTOCOL_DUNDERS = {"__init__", "__str__", "__repr__", "__len__", "__eq__", "__ne__", "__hash__", "__iter__", "__next__", "__enter__", "__exit__", "__lt__", "__le__", "__gt__", "__ge__", "__add__", "__sub__", "__mul__", "__truediv__", "__floordiv__", "__mod__", "__bool__", "__call__", "__contains__", "__getitem__", "__setitem__", "__delitem__"}
ROOT = Path(__file__).resolve().parent
FENCE = re.compile(r"\s*```python[ \t]*\r?\n(.*?)\r?\n```[ \t]*\s*", re.DOTALL)
EXPORTS = (
    (__future__, "annotations"),
    (bisect, "bisect bisect_left bisect_right insort insort_left insort_right"),
    (collections, "Counter OrderedDict defaultdict deque namedtuple"),
    (copy, "copy deepcopy"),
    (dataclasses, "dataclass field fields is_dataclass replace"),
    (enum, "Enum IntEnum auto unique"),
    (functools, "cache lru_cache partial reduce total_ordering wraps"),
    (heapq, "heapify heappop heappush heappushpop heapreplace merge nlargest nsmallest"),
    (itertools, "accumulate chain combinations combinations_with_replacement compress count "
                "cycle dropwhile filterfalse groupby islice permutations product repeat "
                "starmap takewhile tee zip_longest"),
    (math, "ceil comb fabs floor fmod gcd inf isclose isfinite isnan lcm log log2 log10 nan pi sqrt trunc"),
    (operator, "add and_ eq floordiv ge gt index invert itemgetter le lt mod mul ne neg not_ "
               "or_ pos sub xor"),
    (typing, "Any Callable Deque Dict Iterable Iterator List Literal Mapping NamedTuple "
             "Optional Sequence Set Tuple TypedDict TypeVar Union"),
)
STDLIB_CODE_NAMESPACES = (vars(collections), vars(dataclasses))
ALLOWED_IMPORTS = {"copy", "math", "itertools", "functools", "collections"}
STDLIB_INTROSPECTION_NAMESPACES = STDLIB_CODE_NAMESPACES + (
    vars(enum), vars(functools), vars(inspect), vars(typing),
)


def read_artifact(path):
    answer = path.read_text(encoding="utf-8")
    block = FENCE.fullmatch(answer)
    if not block or any(line.lstrip().startswith("```") for line in block[1].splitlines()):
        raise ValueError("expected one python fence and no other content")
    return block[1]


def checked_code(source, path):
    tree = ast.parse(source, filename=path)
    for node in ast.walk(tree):
        if (isinstance(node, ast.Constant) and type(node.value) in (float, complex)
                or isinstance(node, ast.Name) and node.id in ("float", "complex")
                or isinstance(node, (ast.BinOp, ast.AugAssign)) and isinstance(node.op, ast.Div)):
            raise ValueError("use integer arithmetic")
        if isinstance(node, ast.Attribute) and (
                (node.attr.startswith("__") and node.attr not in PROTOCOL_DUNDERS)
                or node.attr in ("format", "format_map")):
            raise ValueError("reflective interpreter access is disallowed")
        if isinstance(node, ast.Name) and node.id in {
            "__builtins__", "__loader__", "__spec__", "__file__", "__package__", "__cached__",
        }:
            raise ValueError("interpreter metadata access is disallowed")
    return compile(tree, path, "exec", dont_inherit=True)


def restricted_builtins(violations):
    allowed = {}
    for source, names in EXPORTS:
        facade = types.ModuleType(source.__name__)
        for name in names.split():
            setattr(facade, name, getattr(source, name))
        allowed[source.__name__] = facade

    def reject(operation):
        violations.append(operation)
        raise PermissionError(operation)

    def checked_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level or name not in allowed:
            reject("disallowed import")
        if any(field.startswith("_") for field in fromlist or ()):
            reject("disallowed import name")
        return allowed[name]

    def checked_attribute(operation):
        def access(obj, name, *args):
            if (name.startswith("__") and name not in PROTOCOL_DUNDERS) or name in ("format", "format_map"):
                reject("disallowed reflective access")
            return operation(obj, name, *args)
        return access

    names = (
        "__build_class__ abs all any ascii bin bool bytearray bytes callable chr classmethod "
        "dict divmod enumerate filter format frozenset hash hex int isinstance issubclass iter "
        "len list map max min next object oct ord pow print property range repr reversed round "
        "id set slice sorted staticmethod str sum super tuple type zip"
    )
    namespace = {name: getattr(builtins, name) for name in names.split()}
    # ordinary constants a correct answer may reference
    namespace.update({"NotImplemented": NotImplemented, "Ellipsis": Ellipsis})
    namespace.update({
        name: value for name, value in vars(builtins).items()
        if isinstance(value, type) and issubclass(value, BaseException)
    })
    namespace.update({
        "__import__": checked_import,
        "getattr": checked_attribute(getattr),
        "setattr": checked_attribute(setattr),
        "hasattr": checked_attribute(hasattr),
        "delattr": checked_attribute(delattr),
        "open": lambda *args, **kwargs: reject("file access"),
        "input": lambda *args, **kwargs: reject("external input"),
    })
    return namespace


def check_result(value, depth=0):
    if depth > 24:
        raise ValueError("result is nested too deeply")
    value_type = type(value)
    if value_type is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise ValueError("result keys must be plain strings")
            check_result(item, depth + 1)
    elif value_type is list:
        for item in value:
            check_result(item, depth + 1)
    elif value is not None and value_type not in (str, int):
        raise ValueError("result must use plain integer JSON values")


def child(path, api):
    try:
        data = json.load(sys.stdin)
        module_spec = importlib.util.spec_from_file_location("candidate", path)
        code = checked_code(module_spec.loader.get_source("candidate"), path)
        module = importlib.util.module_from_spec(module_spec)
        sys.modules[module_spec.name] = module
        violations = []
        module.__dict__["__builtins__"] = restricted_builtins(violations)

        _in_audit = []

        def audit(action, args):
            # Anything the standard library does on its own behalf is not candidate behaviour. Class
            # construction (typing.NamedTuple, dataclasses, enum) raises a changing set of low-level
            # audit events, and enumerating them one by one kept failing correct implementations that
            # used imports the prompt offers. The rule is origin-based: a stdlib frame is trusted, a
            # candidate frame is not, and the grader runs in a separate process.
            if _in_audit:
                return
            _in_audit.append(1)
            try:
                try:
                    _frame_file = sys._getframe(1).f_code.co_filename
                except Exception:
                    _frame_file = ""
            finally:
                _in_audit.pop()
            if (_frame_file.startswith("<frozen") or "/lib/python" in _frame_file
                    or "site-packages" in _frame_file):
                return
            if action in ("builtins.id", "sys._getframe", "sys._getframemodulename",
                           "sys._current_frames"):
                return
            if action == "import" and args and args[0] in ALLOWED_IMPORTS:
                return
            if action == "exec" and args[0] is code:
                return
            if action in ("compile", "exec"):
                # Code produced by the standard library itself (collections.namedtuple and friends) is
                # not candidate code. Rejecting it made the sandbox fail correct implementations that
                # used an import the prompt explicitly offers, so it is identified by origin, not by
                # the caller's globals alone.
                _origin = getattr(args[0], "co_filename", "")
                if not _origin and len(args) > 1 and isinstance(args[1], str):
                    _origin = args[1]
                if _origin and ("/lib/python" in _origin or _origin.startswith("<frozen")
                                or "site-packages" in _origin):
                    return
                namespace = sys._getframe(1).f_globals
                if any(namespace is trusted for trusted in STDLIB_CODE_NAMESPACES):
                    return
            if action in ("object.__getattr__", "object.__setattr__"):
                # Class construction (typing.NamedTuple, dataclasses) touches these from the candidate's
                # own namespace, which is not a stdlib namespace. The prompt offers those forms, so
                # rejecting them failed correct implementations. Frame inspection remains blocked
                # elsewhere, and the grader runs in a separate process, so this does not expose it.
                return
            violations.append(action)
            raise PermissionError("disallowed runtime operation")

        sys.addaudithook(audit)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            exec(code, module.__dict__)
            function = getattr(module, api, None)
            if not callable(function):
                raise ValueError("required API is missing")
            result = function(data)
        if violations:
            raise PermissionError("candidate attempted a disallowed operation")
        check_result(result)
        print(json.dumps(result, allow_nan=False))
    except BaseException as error:
        print("candidate failed: " + type(error).__name__, file=sys.stderr)
        return 1
    return 0


def evaluate(case, api, artifact):
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
             "--candidate", str(artifact), api],
            input=json.dumps(case), text=True, capture_output=True,
            timeout=3, cwd=artifact.parent, env={},
        )
    except subprocess.TimeoutExpired:
        return None, "candidate exceeded 3-second case limit"
    if proc.returncode:
        return None, proc.stderr.strip() or f"candidate exited {proc.returncode}"
    try:
        return json.loads(proc.stdout), None
    except ValueError:
        return None, "candidate did not return a result"


def grade(workdir):
    try:
        source = read_artifact(workdir / "model_output.txt")
    except (OSError, ValueError) as error:
        print(f"FAIL artifact: {error}")
        return 1
    print("PASS artifact")
    suite = json.loads((ROOT / "cases.json").read_text(encoding="utf-8"))
    failures = 0
    causal_failures = 0
    with tempfile.TemporaryDirectory(prefix="ofeb-candidate-") as directory:
        artifact = Path(directory) / "submission.py"
        artifact.write_text(source, encoding="utf-8")
        for test in suite["cases"]:
            data = json.loads((ROOT / test["input"]).read_text(encoding="utf-8"))
            actual, error = evaluate(data, suite["api"], artifact)
            expected = test["expected"]
            # Canonical JSON comparison distinguishes numeric types and ignores key order.
            if error is None and json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
                error = f"expected {expected!r}, received {actual!r}"
            if error is None:
                print(f"PASS {test['name']}")
            else:
                print(f"FAIL {test['name']}: {error}")
                failures += 1
                causal_failures += test["kind"] == "causality"
    print(f"CAUSALITY PROBE {'FAIL' if causal_failures else 'OK'}")
    return int(bool(failures))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--candidate":
        sys.exit(child(sys.argv[2], sys.argv[3]))
    if len(sys.argv) != 2:
        sys.exit("usage: grader.py WORKDIR")
    sys.exit(grade(Path(sys.argv[1])))
