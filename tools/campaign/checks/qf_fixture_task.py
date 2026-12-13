#!/usr/bin/env python3
"""Grade one task from an existing fixture suite (suite_v3 / realworld_suite / utf8_suite).

The task text and its recorded test cases are used unchanged; this only adapts the harness contract.
Usage: qf_fixture_task.py <workspace> <source> <task_id>
"""
import base64
import importlib.util
import json
import os
import re
import sys

FIX = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/fixtures"
SRC = {"suite_v3": "suite_v3.json", "realworld_suite": "realworld_suite.json",
       "utf8_suite": "utf8_suite.json"}


def decode(x):
    if isinstance(x, dict) and "__b64__" in x:
        return base64.b64decode(x["__b64__"])
    if isinstance(x, list):
        return [decode(v) for v in x]
    if isinstance(x, dict):
        return {k: decode(v) for k, v in x.items()}
    return x


def find_task(src, tid):
    doc = json.load(open(os.path.join(FIX, SRC[src])))
    if isinstance(doc, list):
        for t in doc:
            if t.get("id") == tid:
                return t
        return None
    for group in doc.values():
        if isinstance(group, list):
            for t in group:
                if isinstance(t, dict) and t.get("id") == tid:
                    return t
    return None


def main():
    ws, src, tid = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3]
    task = find_task(src, tid)
    if not task:
        print("REFUSED: %s not in the pinned %s fixture" % (tid, src))
        return 1
    raw = os.path.join(ws, "model_output.txt")
    if not os.path.exists(raw):
        print("no model output captured")
        return 1
    text = open(raw, errors="replace").read()
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    if blocks:
        code = max(blocks, key=len)
    else:
        m = re.search(r"```(?:python|py)?[ \t]*\n(.*)\Z", text, re.S)
        code = (m.group(1) if m else text).rstrip()
        if code.endswith("```"):
            code = code[:-3]
    fn_name = task["fn"]
    if fn_name not in code:
        m = re.search(r"((?:from |import ).*)", text, re.S)
        code = m.group(1) if m else code
    p = os.path.join(ws, "candidate_task.py")
    open(p, "w").write(code)
    spec = importlib.util.spec_from_file_location("candidate_task", p)
    if spec is None or spec.loader is None:
        print("cannot build an import spec")
        return 1
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception as exc:  # noqa: BLE001
        print("candidate module failed to import: %r" % (exc,))
        return 1
    fn = getattr(mod, fn_name, None)
    if fn is None:
        print("candidate does not define %s" % fn_name)
        return 1
    cases = task.get("tests", [])
    passed = 0
    for i, case in enumerate(cases):
        args, want = decode(case[0]), decode(case[1])
        try:
            got = fn(*args) if isinstance(args, list) else fn(args)
        except Exception as exc:  # noqa: BLE001
            print("case %d raised %r" % (i, exc))
            continue
        if got == want:
            passed += 1
        else:
            print("case %d FAILED: got %r want %r" % (i, got, want))
    print("%d/%d assertions passed" % (passed, len(cases)))
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
