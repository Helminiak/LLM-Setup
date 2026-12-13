#!/usr/bin/env python3
"""Replay the independent challenger's unsafe implementations against the corrected graders.

The challenger wrote these before the guided correction. The question is not whether the author's validator
passes — it does — but whether each implementation that USED TO PASS the grader now fails, and fails for the
right reason (an assertion about the returned value, not an exception or an import error).

Usage: python3 replay_challenge.py q13|q15 [--json]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

TASKS = "/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks"
CH = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/claude-acceptance/work/challenge"

DIRS = {
    "q13": [("mut13", "mut13.json"), ("mut13b", "mut13b.json")],
    "q15": [("mut15", "mut15.json"), ("mut15b", "mut15b.json")],
}


def grade(task, body):
    wd = tempfile.mkdtemp()
    try:
        with open(os.path.join(wd, "model_output.txt"), "w") as f:
            f.write("```python\n" + body.rstrip() + "\n```\n")
        cmd = "python3 %s/%s/grader.py ." % (TASKS, task)
        p = subprocess.run(cmd, shell=True, cwd=wd, capture_output=True, text=True, timeout=300)
        return p.returncode, (p.stdout + p.stderr)
    finally:
        shutil.rmtree(wd, ignore_errors=True)


def main():
    task = sys.argv[1]
    rows = []
    for sub, js in DIRS[task]:
        d = os.path.join(CH, sub)
        rec = json.load(open(os.path.join(CH, js)))
        for name in sorted(rec):
            path = os.path.join(d, name + ".py")
            if not os.path.isfile(path):
                rows.append({"id": name, "inv": rec[name].get("inv"), "status": "missing"})
                continue
            rc, out = grade(task, open(path).read())
            tail = [l.strip() for l in out.splitlines() if "FAIL" in l][:1]
            exception = "candidate failed" in out or "PermissionError" in out or "Traceback" in out
            rows.append({
                "id": name, "inv": rec[name].get("inv"), "was_rc": rec[name].get("rc"),
                "now_rc": rc, "caught_by_assertion": rc != 0 and not exception,
                "caught_by_exception": exception, "case": tail[0][:110] if tail else "",
            })

    live = [r for r in rows if r.get("now_rc") == 0]
    caught = [r for r in rows if r.get("caught_by_assertion")]
    by_exc = [r for r in rows if r.get("caught_by_exception")]
    print("%s — challenger replay: %d implementations, %d now rejected by an assertion, "
          "%d rejected by an exception, %d STILL PASS" % (task, len(rows), len(caught), len(by_exc), len(live)))
    for r in live:
        print("   STILL PASSES  %-5s %-34s %s" % (r["id"], r.get("inv"), ""))
    for r in by_exc:
        print("   caught by EXCEPTION (not counted)  %-5s %s" % (r["id"], r.get("inv")))
    if "--json" in sys.argv:
        print(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
