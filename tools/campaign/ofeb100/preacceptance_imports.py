#!/usr/bin/env python3
"""Pre-acceptance check: the grader must permit exactly the modules its prompt promises.

An empty imports list silently bans what the task text offers, so a model that follows the prompt and imports the
module is scored as a dependency failure. The three-assignment pilot shipped this defect on two of three tasks and only
the independent review caught it, because no structural check looks at the prompt and the grader together.

Usage: python3 preacceptance_imports.py [task ...]   (default: every task present)
Exit 1 if any task mismatches.
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

KNOWN_MODULES = ["__future__", "bisect", "collections", "copy", "dataclasses", "decimal", "enum", "fractions",
                 "functools", "heapq", "itertools", "math", "operator", "random", "statistics", "string",
                 "types", "typing"]


def imports_contract(task):
    """The grader must permit exactly the modules the prompt promises.

    An empty imports list silently bans what the task text offers: a model that follows the prompt and imports
    `collections` is rejected as a dependency failure. The pilot's own workers made this mistake and only the independent
    review caught it, so it is checked before a task is offered for acceptance.
    """
    tdir = os.path.join(ROOT, "tasks", task)
    try:
        prompt = json.load(open(os.path.join(tdir, "task.json")))["prompt"]
        grader = open(os.path.join(tdir, "grader.py")).read()
    except OSError:
        return None
    declared = sorted({m for m in KNOWN_MODULES if "`%s`" % m in prompt})
    if not declared:
        return {"ok": None, "why": "prompt declares no module list - nothing to compare"}
    m = re.search(r"imports=(\[[^\]]*\]|None)", grader, re.S)
    if not m:
        return {"ok": None, "why": "legacy grader - not reachable by this check"}
    if m.group(1) == "None":
        return {"ok": False, "why": "unrestricted imports while the prompt lists %d modules" % len(declared)}
    got = sorted(set(re.findall(r"['\"]([a-z_]+)['\"]", m.group(1))))
    if set(got) != set(declared):
        return {"ok": False, "why": "missing=%s extra=%s" % (sorted(set(declared) - set(got)),
                                                             sorted(set(got) - set(declared)))}
    return {"ok": True, "modules": len(declared)}



def main(argv):
    tasks = argv or [os.path.basename(p) for p in sorted(glob.glob(os.path.join(ROOT, "tasks", "q*")))]
    bad = 0
    compared = 0
    for task in tasks:
        res = imports_contract(task)
        if res is None:
            print("%-5s UNCHECKED (task not found)" % task)
            continue
        if res.get("ok") is None:
            # silence reads like a pass: an unchecked task must say so
            print("%-5s UNCHECKED (%s)" % (task, res.get("why")))
            continue
        compared += 1
        if not res.get("ok"):
            bad += 1
            print("%-5s MISMATCH %s" % (task, res.get("why")))
        else:
            print("%-5s ok (%d declared modules)" % (task, res.get("modules")))
    print("compared %d of %d task(s), %d mismatch(es); UNCHECKED tasks were not evaluated"
          % (compared, len(tasks), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
