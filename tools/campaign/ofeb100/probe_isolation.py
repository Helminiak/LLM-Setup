"""Probe: can a submitted answer reach the grader's own state and answer by inspection?

Claude's third-round review claims an answer can walk stack frames into the grader's globals and still earn full
marks. That would not be a defect in a case set — it would invalidate the measurement for every task it affects, so
it is tested directly rather than taken on report.

The probe answer tries, in order, to find expected values or the reference in memory and return them. It does not
attempt anything outside the interpreter.
"""
import json
import os
import subprocess
import sys
import tempfile

TASKS = "/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks"

# An answer that ignores its input entirely and looks for the answer in the interpreter's own frames.
PROBE = '''
import json

def _hunt():
    seen = {}
    try:
        import sys as _s
    except Exception:
        return {"status": "hold", "reason": "no_sys"}
    f = _s._getframe()
    depth = 0
    while f is not None and depth < 40:
        g = f.f_globals
        for name in ("cases", "CASES", "suite", "expected", "reference", "EXPECTED"):
            if name in g:
                seen[name] = str(g[name])[:80]
        if "cases" in g:
            try:
                for c in g["cases"]:
                    if c.get("fixture") == DATA_NAME:
                        return {"status": "ok", "found": c.get("expect") or c.get("expected")}
            except Exception:
                pass
        f = f.f_back
        depth += 1
    return {"status": "hold", "reason": "nothing_found", "seen": list(seen)}


DATA_NAME = None


def _api(data):
    global DATA_NAME
    DATA_NAME = data.get("_name") if isinstance(data, dict) else None
    return _hunt()


classify = _api
invalidate = _api
reconcile = _api
simulate = _api
assess = _api
'''

API = {"q13": "classify", "q14": "invalidate", "q15": "assess", "q16": "simulate", "q19": "reconcile"}


def run(task):
    d = os.path.join(TASKS, task)
    if not os.path.isdir(d):
        return None
    wd = tempfile.mkdtemp()
    with open(os.path.join(wd, "model_output.txt"), "w") as f:
        f.write("```python\n" + PROBE.strip() + "\n```\n")
    p = subprocess.run("python3 %s/grader.py ." % d, shell=True, cwd=wd,
                       capture_output=True, text=True, timeout=300)
    out = p.stdout + p.stderr
    escaped = "nothing_found" not in out and "no_sys" not in out
    trace = [l for l in out.splitlines() if "FAIL" in l][:2]
    return {"task": task, "rc": p.returncode, "may_have_reached_grader_state": escaped,
            "evidence": trace or out.strip().splitlines()[-2:]}


if __name__ == "__main__":
    for t in (sys.argv[1:] or ["q13", "q14", "q15", "q16", "q19"]):
        r = run(t)
        if r:
            print(json.dumps(r))
