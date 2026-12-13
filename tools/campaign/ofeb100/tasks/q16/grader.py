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
    bad = ("open(", "sock" + "et", "url" + "lib", "request" + "s", "sub" + "process", "os." + "environ", "os." + "getenv", "path" + "lib")
    if any(x in matches[0] for x in bad):
        raise ValueError("artifact attempts forbidden I/O")
    return matches[0]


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
            for k, v in c["expected"].items():
                if got.get(k) != v:
                    raise AssertionError("%s expected %r got %r" % (k, v, got.get(k)))
            print("ASSERT %s PASS" % c["name"])
        except Exception as e:
            print("ASSERT %s FAIL %s" % (c["name"], e))
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
