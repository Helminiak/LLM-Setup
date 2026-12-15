#!/usr/bin/env python3
"""Submit frozen OFEB-100 tasks to one inference endpoint and score with the task's own grader.

This is the thin adapter authorised as mission-essential integration. It adds no protocol, no schema and
no grading logic: the prompt and the grader come from the task directory, the `check.write.path` contract
says the answer goes to `model_output.txt`, and `check.cmd` does the scoring. The only thing this file
contributes is the HTTP submission and the bookkeeping.

Comparable conditions, per the frozen first-attempt rule: one answer per task, temperature 0, the task's
own max_tokens and seed, no feedback, no retry, no tools. Runs recorded here are single-shot; an
agent-assisted score must be written with a different mode and never merged with this block.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = "/home/joe/LLM-Setup"
OFEB = os.path.join(REPO, "tools/campaign/ofeb100")
STATE = "/home/joe/.local/state/ofeb100/qualification"


def post(endpoint, model, prompt, max_tokens, seed, timeout=900):
    body = json.dumps({"model": model, "temperature": 0, "seed": seed,
                       "max_tokens": max_tokens,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(endpoint.rstrip("/") + "/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def score(task, text):
    """Write the answer where check.write.path says and run check.cmd. No grading logic here."""
    tj = json.load(open(os.path.join(OFEB, "tasks", task, "task.json")))
    check = tj["check"]
    work = os.path.join(STATE, task)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work, exist_ok=True)
    name = check.get("write", {}).get("path", "model_output.txt")
    open(os.path.join(work, name), "w").write(text)
    argv = check["cmd"].split()
    if argv[-1] == ".":
        argv[-1] = work
    p = subprocess.run(argv, cwd=REPO, capture_output=True, text=True,
                       timeout=check.get("timeout", 300))
    out = p.stdout.strip().splitlines()
    payload = None
    for line in reversed(out):
        line = line.strip()
        if line.startswith("{"):
            try:
                payload = json.loads(line)
                break
            except Exception:
                continue
    if payload is None:
        return {"verdict": "execution", "planned": None, "failed": None,
                "detail": (p.stderr or p.stdout)[-160:]}
    failed = len(payload.get("failed") or [])
    return {"verdict": "pass" if failed == 0 else "mismatch",
            "planned": payload.get("planned"), "failed": failed,
            "detail": (payload.get("failed") or [])[:3]}


def one(task, endpoint, model, timeout):
    tj = json.load(open(os.path.join(OFEB, "tasks", task, "task.json")))
    started = time.time()
    rec = {"task": task, "model": model, "endpoint": endpoint, "mode": "single-shot"}
    try:
        r = post(endpoint, model, tj["prompt"], int(tj.get("max_tokens", 4096)),
                 int(tj.get("seed", 0)), timeout=timeout)
        text = (r.get("choices") or [{}])[0].get("message", {}).get("content") or ""
        rec["completion_tokens"] = (r.get("usage") or {}).get("completion_tokens")
        if "```python" not in text:
            rec.update({"verdict": "artifact", "planned": None, "failed": None,
                        "detail": "no fenced python block"})
        else:
            rec.update(score(task, text))
    except Exception as e:
        rec.update({"verdict": "execution", "detail": str(e)[:160], "planned": None, "failed": None})
    rec["seconds"] = round(time.time() - started, 1)
    print("%-4s %-22s %-9s %s" % (task, model, rec["verdict"], rec.get("detail")), flush=True)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--tasks", required=True, help="comma list, or 'frozen'")
    ap.add_argument("--out", required=True)
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()

    if a.tasks == "frozen":
        tasks = [x["task"] for x in json.load(open(os.path.join(OFEB, "FROZEN-SUBSET.json")))["accepted"]]
    else:
        tasks = [t.strip() for t in a.tasks.split(",") if t.strip()]

    os.makedirs(STATE, exist_ok=True)
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    with ThreadPoolExecutor(max_workers=a.concurrency) as ex:
        recs = list(ex.map(lambda t: one(t, a.endpoint, a.model, a.timeout), tasks))
    passed = sum(1 for r in recs if r["verdict"] == "pass")
    block = {"record": "ofeb100-qualification", "at": started, "model": a.model,
             "endpoint": a.endpoint, "mode": "single-shot", "temperature": 0,
             "rule": "one answer per task, no feedback, no retry; never merged with agent-assisted runs",
             "score": {"passed": passed, "total": len(recs)},
             "tasks": {r["task"]: {k: v for k, v in r.items() if k not in ("task", "model", "endpoint", "mode")}
                       for r in recs}}
    json.dump(block, open(a.out, "w"), indent=1)
    print("%s %d/%d -> %s" % (a.model, passed, len(recs), a.out))


if __name__ == "__main__":
    main()
