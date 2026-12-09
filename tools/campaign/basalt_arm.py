#!/usr/bin/env python3
"""Request-mode arms against the Basalt lane (GPU0, :19297), graded with the frozen suite graders.

Basalt is not a llama-server: it has no /props and its own timing block, so the runner's server-mode
path does not apply. What must stay identical is the request shape the frozen suite uses (same
prompts, same seeds, same graders, same per-task completion budget unless the arm says otherwise) —
otherwise a comparison against the GPU1 arms measures the harness, not the model.

  basalt_arm.py --label basalt-high-b16384 --effort high --budget 16384 --repeats 2 \
                --tasks eng05-fix,eng06-analyser,num-half-even
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

# derived, not hard-coded: these scripts live in <repo>/tools/campaign/, so the repo root is two
# levels up. CAMPAIGN_ROOT overrides it for an out-of-tree run.
ROOT = os.environ.get("CAMPAIGN_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "campaign"))
from checkrun import check_env, expand, run_check  # noqa: E402
import paths  # noqa: E402  - shared locations, so CAMPAIGN_RUNS/TMPDIR are honoured here too

BASE = "http://127.0.0.1:19297"
MODEL = "qwen4-35b-a3b"


def one(task, effort, budget, seed, workdir):
    payload = {"model": MODEL,
               "messages": [{"role": "user", "content": task["prompt"]}],
               "max_tokens": budget,
               "temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0,
               "seed": seed, "stream": False}
    if effort:
        payload["reasoning_effort"] = effort
    t0 = time.perf_counter()
    req = urllib.request.Request(BASE + "/v1/chat/completions",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=3600) as r:
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"id": task["id"], "ok": False, "error": f"HTTP {e.code}: {e.read()[:300]!r}",
                "wall_ms": int((time.perf_counter() - t0) * 1000)}
    except Exception as e:
        return {"id": task["id"], "ok": False, "error": repr(e)[:200],
                "wall_ms": int((time.perf_counter() - t0) * 1000)}
    wall = time.perf_counter() - t0
    ch = (d.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    text = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or ""
    u = d.get("usage") or {}
    tim = d.get("timings") or {}
    out = {"id": task["id"], "ok": True, "wall_ms": int(wall * 1000),
           "completion_tokens": u.get("completion_tokens"),
           "prompt_tokens": u.get("prompt_tokens"),
           "reasoning_chars": len(reasoning),
           "reasoning_tokens_est": max(1, round(len(reasoning) / 4)) if reasoning else None,
           "content_chars": len(text),
           "decode_tps": tim.get("predicted_per_second"),
           "finish_reason": ch.get("finish_reason"),
           "text_sha256": hashlib.sha256(text.encode()).hexdigest()[:16]}
    out["truncated"] = out["finish_reason"] == "length"
    chk = task.get("check")
    if chk:
        p, wd = run_check(dict(chk, workdir=workdir), text=text, workdir=workdir)
        out["check_rc"] = p.returncode
        out["check_tail"] = (p.stdout + p.stderr).strip().splitlines()[-3:]
        out["accepted"] = p.returncode == 0
        out["workdir"] = wd
    else:
        out["accepted"] = None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--effort", default=None)
    ap.add_argument("--budget", type=int, default=16384)
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--tasks", default=None, help="comma-separated task ids; default all")
    ap.add_argument("--suite", default=os.path.join(ROOT, "tools/campaign/suites/eng-core.jsonl"))
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "results/dual-gpu-ab-2026-12-07/experiments"))
    ap.add_argument("--base", default=BASE, help="endpoint base; default Basalt GPU0 :19297")
    ap.add_argument("--model", default=MODEL)
    a = ap.parse_args()
    globals()["BASE"] = a.base      # one() reads the module-level names
    globals()["MODEL"] = a.model
    tasks = [json.loads(l) for l in open(a.suite) if l.strip()]
    if a.tasks:
        want = set(a.tasks.split(","))
        tasks = [t for t in tasks if t["id"] in want]
        missing = want - {t["id"] for t in tasks}
        if missing:
            raise SystemExit(f"unknown task ids: {sorted(missing)}")
    env = check_env()
    runs = paths.RUNS
    rows = []
    t_run = time.perf_counter()
    for rep in range(a.repeats):
        for t in tasks:
            wd = os.path.join(runs, a.label, t["id"], f"rep{rep}")
            r = one({**t, "max_tokens": a.budget}, a.effort, a.budget,
                    int(t.get("seed", 1234)) + rep, wd)
            r["repeat"] = rep
            rows.append(r)
            mark = ("accepted" if r.get("accepted") else
                    "rejected" if r.get("ok") else "ERROR")
            print(f"  {t['id']:<18} rep{rep} {r.get('wall_ms', 0):>7} ms "
                  f"ct={r.get('completion_tokens')} {mark}", flush=True)
    elapsed = time.perf_counter() - t_run
    done = [r for r in rows if r.get("ok")]
    acc = [r for r in done if r.get("accepted")]
    lat = sorted(r["wall_ms"] for r in done) or [0]
    ct = sum(r.get("completion_tokens") or 0 for r in done)
    rt = sum((r.get("reasoning_tokens_est") or 0) for r in done)
    summary = {"arm": a.label, "effort": a.effort, "budget": a.budget, "repeats": a.repeats,
               "requests": len(rows), "errors": len(rows) - len(done),
               "accepted": len(acc),
               "attempted_acceptance": len([r for r in done if r.get("accepted") is not None]),
               "first_pass_rate": round(len(acc) / len(done), 4) if done else None,
               "truncations": len([r for r in done if r.get("truncated")]),
               "median_wall_ms": lat[len(lat) // 2],
               "completion_tokens": ct, "reasoning_tokens_est": rt,
               "tokens_per_accepted": round(ct / len(acc), 1) if acc else None,
               "elapsed_s": round(elapsed, 1),
               "accepted_per_hour": round(len(acc) / (elapsed / 3600.0), 2) if elapsed else None}
    rec = {"spec": {"lane": "basalt-gpu0", "port": 19297, "model": MODEL},
           "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "summary": summary, "rows": rows}
    os.makedirs(a.out_dir, exist_ok=True)
    path = os.path.join(a.out_dir, f"{a.label}-{time.strftime('%Y%m%dT%H%M%S')}.json")
    json.dump(rec, open(path, "w"), indent=1)
    print(json.dumps(summary, indent=1))
    print(f"written {path}")


if __name__ == "__main__":
    main()
