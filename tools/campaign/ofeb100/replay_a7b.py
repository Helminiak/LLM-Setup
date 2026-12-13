#!/usr/bin/env python3
"""Replay the second-round independent challenger's incorrect answers against the corrected graders.

The challenger produced these before the guided correction and recorded which were marked wrong at the time. The
question now is whether each is rejected by the corrected marking script, and rejected by an assertion about the
answer rather than by a crash.

Usage: python3 replay_a7b.py q14|q16|q19
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

TASKS = "/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks"
BASE = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/claude-acceptance/work/a7b"


def mark(task, body):
    wd = tempfile.mkdtemp()
    try:
        with open(os.path.join(wd, "model_output.txt"), "w") as f:
            f.write("```python\n" + body.rstrip() + "\n```\n")
        p = subprocess.run("python3 %s/%s/grader.py ." % (TASKS, task), shell=True, cwd=wd,
                           capture_output=True, text=True, timeout=300)
        return p.returncode, p.stdout + p.stderr
    finally:
        shutil.rmtree(wd, ignore_errors=True)


def main():
    task = sys.argv[1]
    rec = {r["id"]: r for r in json.load(open(os.path.join(BASE, "results.json")))[task]}
    rows = []
    for path in sorted(glob.glob(os.path.join(BASE, task, "attacks", "*.py"))):
        name = os.path.basename(path)[:-3]
        rc, out = mark(task, open(path).read())
        exc = "candidate failed" in out or "PermissionError" in out or "Traceback" in out
        rows.append({"id": name, "inv": rec.get(name, {}).get("inv"),
                     "was_caught": rec.get(name, {}).get("caught"),
                     "now_rc": rc, "assertion": rc != 0 and not exc, "exc": exc})
    still = [r for r in rows if r["now_rc"] == 0]
    print("%s — %d answers replayed: %d rejected by an assertion, %d by a crash, %d STILL MARKED CORRECT"
          % (task, len(rows), sum(1 for r in rows if r["assertion"]), sum(1 for r in rows if r["exc"]), len(still)))
    for r in still:
        print("   STILL MARKED CORRECT  %-4s %s" % (r["id"], r["inv"]))
    for r in rows:
        if r["exc"]:
            print("   rejected by a crash (not counted)  %-4s %s" % (r["id"], r["inv"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
