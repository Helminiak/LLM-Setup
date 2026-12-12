#!/usr/bin/env python3
"""Grade one task from the existing suite_v3 fixtures, reusing its own recorded test cases.

This is an adapter, not a new benchmark: the task text and the expected values are the ones already
in results/dual-gpu-ab-2026-12-07/fixtures/suite_v3.json, used unchanged by the earlier qualification.
Only the harness contract differs (jsonl check.cmd here, the suite's own runner there).
"""
import base64
import importlib.util
import json
import os
import re
import sys

SUITE = "/home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07/fixtures/suite_v3.json"


def decode(x):
    if isinstance(x, dict) and "__b64__" in x:
        return base64.b64decode(x["__b64__"])
    if isinstance(x, list):
        return [decode(v) for v in x]
    if isinstance(x, dict):
        return {k: decode(v) for k, v in x.items()}
    return x


def main():
    if len(sys.argv) < 3:
        print("usage: qf_suitev3_task.py <workspace> <task_id>")
        return 1
    ws, task_id = os.path.abspath(sys.argv[1]), sys.argv[2]
    suite = json.load(open(SUITE))
    task = None
    for group in ("code", "code_hard"):
        for t in suite.get(group, []):
            if t["id"] == task_id:
                task = t
    if task is None:
        print("REFUSED: task %s is not in the pinned suite fixture" % task_id)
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
        # Tolerate an unterminated fence: models routinely emit the opening ```python and never close
        # it. Without this the extracted "code" still contains the fence marker and fails to import,
        # which scores a formatting slip as a wrong answer. Correctness of the code is what is graded.
        m = re.search(r"```(?:python|py)?[ \t]*\n(.*)\Z", text, re.S)
        code = m.group(1) if m else text
        code = code.rstrip()
        if code.endswith("```"):
            code = code[:-3]
    fn_name = task["fn"]
    if fn_name not in code:
        m = re.search(r"((?:from |import ).*)", text, re.S)
        code = m.group(1) if m else text
    src = os.path.join(ws, "candidate_task.py")
    open(src, "w").write(code)
    spec = importlib.util.spec_from_file_location("candidate_task", src)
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
