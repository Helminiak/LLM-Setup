import ast
import json
import os
import re
import subprocess
import sys
import tempfile


def extract(text):
    matches = re.findall(r"^```python\n(.*?)^```[ \t]*$", text, re.M | re.S)
    if len(matches) != 1 or text[:text.find("```python")].strip() or text[text.rfind("```")+3:].strip():
        raise ValueError("answer must contain exactly one python fence and no prose")
    ast.parse(matches[0])
    _reject_forbidden_io(matches[0])
    return matches[0]


FORBIDDEN_CALLS = {"open", "eval", "exec", "compile", "__import__", "input", "breakpoint"}
FORBIDDEN_ATTRS = {"socket", "subprocess", "urllib", "requests", "pathlib", "shutil", "http", "ftplib", "ctypes"}
FORBIDDEN_OS = {"environ", "getenv", "system", "popen", "remove", "unlink", "rmdir", "rename", "spawn"}


def _reject_forbidden_io(code):
    """Inspect the parsed module, not the raw text: a comment or a string mentioning open( is not a call."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        raise ValueError("artifact is not valid python")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
            raise ValueError("artifact attempts forbidden I/O: call to %s" % node.func.id)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import) else \
                    [(node.module or "").split(".")[0]]
            for name in names:
                if name in FORBIDDEN_ATTRS or name == "os":
                    raise ValueError("artifact attempts forbidden I/O: import %s" % name)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if node.value.id == "os" and node.attr in FORBIDDEN_OS:
                raise ValueError("artifact attempts forbidden I/O: os.%s" % node.attr)
            if node.value.id in FORBIDDEN_ATTRS:
                raise ValueError("artifact attempts forbidden I/O: %s.%s" % (node.value.id, node.attr))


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
