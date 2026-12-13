#!/usr/bin/env python3
"""Grade thesis_invalidation against the reference semantics for of09."""
import importlib.util
import os
import re
import sys

WS = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")


def candidate_source(fn_name):
    raw = os.path.join(WS, "model_output.txt")
    if not os.path.exists(raw):
        print("no model output captured")
        sys.exit(1)
    text = open(raw, errors="replace").read()
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    code = max(blocks, key=len) if blocks else text
    if fn_name not in code:
        m = re.search(r"((?:from |import ).*)", text, re.S)
        code = m.group(1) if m else text
    return code


def load(fn_name, module_name):
    src = os.path.join(WS, "candidate_%s.py" % module_name)
    open(src, "w").write(candidate_source(fn_name))
    spec = importlib.util.spec_from_file_location("candidate_%s" % module_name, src)
    if spec is None or spec.loader is None:
        print("cannot build an import spec for the candidate")
        sys.exit(1)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:
        print("candidate module failed to import: %r" % (exc,))
        sys.exit(1)
    if not hasattr(mod, fn_name):
        print("candidate does not define %s" % fn_name)
        sys.exit(1)
    return mod


def run(fn_name, module_name, cases, call):
    mod = load(fn_name, module_name)
    fn = getattr(mod, fn_name)
    passed = 0
    for i, case in enumerate(cases):
        try:
            ok, detail = call(fn, *case)
        except Exception as exc:
            print("case %d raised %r" % (i, exc))
            continue
        if ok:
            passed += 1
        else:
            print("case %d FAILED: %s" % (i, detail))
    print("%d/%d assertions passed" % (passed, len(cases)))
    sys.exit(0 if passed == len(cases) else 1)
CASES = [['delta_flip', {'max_adverse_ticks': 4, 'delta_flip': True, 'level_lost': 99.75}, [['delta', 120], ['price', 100.0], ['delta', -30], ['price', 99.75]]], [None, {'max_adverse_ticks': 4, 'delta_flip': False, 'level_lost': 99.75}, [['price', 100.0], ['price', 99.9], ['price', 99.8]]], [None, {'max_adverse_ticks': 4, 'delta_flip': False, 'level_lost': 99.75}, [['price', 100.0], ['price', 100.25]]], ['level_lost', {'max_adverse_ticks': 4, 'delta_flip': False, 'level_lost': 99.75}, [['price', 100.0], ['price', 99.75]]]]

def norm(x):
    if isinstance(x, dict):
        return {str(k): norm(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [norm(v) for v in x]
    if isinstance(x, float):
        return round(x, 6)
    return x


def check(fn, want, *args):
    got = fn(*args)
    if norm(got) != norm(want):
        return False, "got %r want %r" % (got, want)
    return True, ""


run("thesis_invalidation", "of09", CASES, check)
