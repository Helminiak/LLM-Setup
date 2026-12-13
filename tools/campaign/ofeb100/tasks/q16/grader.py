import ast
import json
import os
import re
import subprocess
import sys
import tempfile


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


def extract(text):
    matches = re.findall(r"^```python\n(.*?)^```[ \t]*$", text, re.M | re.S)
    if len(matches) != 1 or text[:text.find("```python")].strip() or text[text.rfind("```")+3:].strip():
        raise ValueError("answer must contain exactly one python fence and no prose")
    ast.parse(matches[0])
    _reject_forbidden_io(matches[0])
    return matches[0]


ALLOWED_MODULES = {"copy", "math", "itertools", "functools", "collections", "dataclasses",
                   "enum", "typing", "bisect", "heapq", "operator", "__future__", "abc", "numbers"}
FORBIDDEN_CALLS = {"open", "eval", "exec", "compile", "__import__", "input", "breakpoint", "vars", "dir"}
FORBIDDEN_ATTRS = {"open", "read", "read_text", "read_bytes", "readlines", "write", "write_text",
                   "write_bytes", "loadtxt", "load", "urlopen", "socket", "system", "popen", "spawn"}


def _reject_forbidden_io(code):
    """Inspect the parsed module. Imports are allowlisted rather than denylisted: a denylist missed a
    candidate that read the answer key with io.open, which is neither a bare open() call nor a module
    name anyone had thought to ban."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        raise ValueError("artifact is not valid python")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                raise ValueError("artifact attempts forbidden I/O: call to %s" % node.func.id)
            if isinstance(node.func, ast.Attribute) and node.func.attr in FORBIDDEN_ATTRS:
                raise ValueError("artifact attempts forbidden I/O: call to .%s()" % node.func.attr)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import) \
                    else [(node.module or "").split(".")[0]]
            for name in names:
                if name not in ALLOWED_MODULES:
                    raise ValueError("artifact imports a module outside the permitted set: %s" % name)
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            raise ValueError("artifact accesses a forbidden attribute: %s" % node.attr)

def invoke(code, payload):
    with tempfile.TemporaryDirectory(prefix="q16-") as d:
        path = os.path.join(d, "candidate.py")
        with open(path, "w") as f:
            f.write(code)
        runner = """import importlib.util,json,sys
spec=importlib.util.spec_from_file_location('candidate',sys.argv[1]); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
x=json.load(sys.stdin); r=m.solve(x['events'],x.get('snapshots',[]),x['decision_time_ns'],x['mark_tick'],x['max_size_contracts'],x['risk_budget_cents'],x['commission_cents_per_contract_side'],x['slippage_ticks']); print(json.dumps(r,sort_keys=True))
"""
        p = subprocess.run([sys.executable, "-c", runner, path], input=json.dumps(payload), text=True, capture_output=True, timeout=4)
        if p.returncode != 0:
            raise RuntimeError(p.stderr[-500:])
        return json.loads(p.stdout)


def main():
    try:
        code = extract(open("model_output.txt").read())
        cases = json.load(open(os.path.join(os.path.dirname(__file__), "cases.json")))["cases"]
    except Exception as e:
        print("FORMAT FAIL", e)
        return 1
    ok = True
    for c in cases:
        payload = json.load(open(os.path.join(os.path.dirname(__file__), "fixtures", c["fixture"])))
        try:
            got = invoke(code, payload)
            expected = c["expected"]
            if c.get("exact") and json.dumps(got, sort_keys=True) != json.dumps(expected, sort_keys=True):
                raise AssertionError("expected %r got %r" % (expected, got))
            for k, v in expected.items():
                if k not in got or got[k] != v:
                    raise AssertionError("%s expected %r got %r" % (k, v, got.get(k)))
            print("ASSERT %s PASS" % c["name"])
        except Exception as e:
            print("ASSERT %s FAIL %s" % (c["name"], e))
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
