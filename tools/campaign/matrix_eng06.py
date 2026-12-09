#!/usr/bin/env python3
"""ENG06 isolation matrix: adapter strength x reasoning effort x completion budget.

One lane load per adapter setting; effort and budget are per-request, so a single load covers the
cells that only differ in those. ENG06 is the only task that has ever failed on every adapter and
also succeeds often enough on the base model to be informative (control 1-2/4, pi-v3 0/4).

Cells (4 attempts each, same seeds across cells so the same reasoning path is attempted):
  xhigh/B0   B0 = the suite's own budget (16384)   — the cell every arm has run
  high/B0                                          — isolates effort
  xhigh/2B0                                        — isolates budget
  high/2B0                                         — isolates interaction
Adapter axis: the same four cells with no adapter (control) vs v3 s1.0.

  matrix_eng06.py --spec specs/exp-31-…json --adapter v3 --owner-directive <path>
  matrix_eng06.py --spec specs/exp-31-…json --adapter none --owner-directive <path>

Records finish_reason and measured completion tokens on every attempt: an estimate is not a
measurement, and `length` is what distinguishes "ran out of budget" from "answered wrongly".
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import runner  # noqa: E402
import basalt_arm  # noqa: E402
from basalt_arm import one  # noqa: E402
from bench_arm import preflight_owner_directed  # noqa: E402

# (effort, budget, repeats). The 2xB0 cells cost up to 32k generated tokens each, so they are
# screened at 2 repeats while the two baseline-budget cells keep 4; the decision they support is
# categorical (does ENG06 stop truncating?), not a rate comparison.
CELLS = [("xhigh", 16384, 4), ("high", 16384, 4), ("xhigh", 32768, 2), ("high", 32768, 2)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--adapter", default="v3", choices=("v3", "none"))
    ap.add_argument("--repeats", type=int, default=4)
    ap.add_argument("--cells", default=None,
                    help='subset, e.g. "xhigh:16384,high:32768"; default all four cells')
    ap.add_argument("--owner-directive", required=True)
    ap.add_argument("--out-dir", default=os.path.join(os.path.dirname(runner.STATE)))
    a = ap.parse_args()
    cells = CELLS
    if a.cells:
        cells = []
        for c in a.cells.split(","):
            e, b = c.split(":")
            reps = next((x[2] for x in CELLS if x[0] == e and x[1] == int(b)), a.repeats)
            cells.append((e, int(b), reps))
        unknown = [c for c in cells if c[:2] not in {(x[0], x[1]) for x in CELLS}]
        if unknown:
            raise SystemExit(f"unknown cells: {unknown}")
    spec = runner.resolve_spec_paths(json.load(open(a.spec)))
    if a.adapter == "none":
        spec.pop("adapter", None)
    spec["port"] = 18997  # avoid colliding with the standing lane's port
    authority = preflight_owner_directed(spec, a.owner_directive)
    suite_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "suites", "eng-core.jsonl")
    suite = [json.loads(l) for l in open(suite_path) if l.strip()]
    task = next(t for t in suite if t["id"] == "eng06-analyser")

    # the imported request helper reads basalt_arm's module-level endpoint. Point it at THIS lane
    # and prove the lane answers as itself; without this the matrix measured GPU0 (Codex review,
    # finding P1-2, 2026-12-09).
    basalt_arm.BASE = f"http://127.0.0.1:{spec['port']}"
    basalt_arm.MODEL = "local"
    unit = runner.start_lane(spec)
    rows = []
    rec = {"arm": f"eng06-matrix-{a.adapter}", "spec": spec, "authority": authority, "unit": unit,
           "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "cells": []}
    try:
        t = runner.wait_health(spec["port"])
        ident = runner.http_json(basalt_arm.BASE + "/v1/models")
        served = [m.get("id") for m in ident.get("data", [])]
        print(f"lane healthy in {t:.0f}s; /v1/models -> {served}", flush=True)
        if not served:
            raise SystemExit("refusing to measure: the lane did not identify itself")
        rec["lane_identity"] = served
        for effort, budget, reps in cells:
            cell = {"effort": effort, "budget": budget, "rows": []}
            for rep in range(reps):
                wd = os.path.join(runner.RUNS, f"eng06-{a.adapter}",
                                  task["id"], f"{effort}-{budget}-rep{rep}")
                r = one(dict(task, max_tokens=budget), effort, budget,
                        int(task.get("seed", 1234)) + rep, wd)
                r["repeat"] = rep
                cell["rows"].append(r)
                print(f"  {effort:5} b{budget} rep{rep} {r.get('wall_ms',0):>7} ms "
                      f"ct={r.get('completion_tokens')} fin={r.get('finish_reason')} "
                      f"{'accepted' if r.get('accepted') else 'rejected'}", flush=True)
            ok = [r for r in cell["rows"] if r.get("ok")]
            cell["accepted"] = sum(1 for r in ok if r.get("accepted"))
            cell["attempts"] = len(ok)
            cell["length_finishes"] = sum(1 for r in ok if r.get("finish_reason") == "length")
            cell["completion_tokens"] = sum(r.get("completion_tokens") or 0 for r in ok)
            rec["cells"].append(cell)
            print(f"  CELL {effort}/b{budget}: {cell['accepted']}/{cell['attempts']} accepted, "
                  f"{cell['length_finishes']} truncated", flush=True)
    finally:
        runner.stop_lane(unit, spec["port"])
    rec["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    os.makedirs(a.out_dir, exist_ok=True)
    path = os.path.join(a.out_dir, f"eng06-matrix-{a.adapter}-{time.strftime('%Y%m%dT%H%M%S')}.json")
    json.dump(rec, open(path, "w"), indent=1)
    print(f"written {path}")
    print(json.dumps([{k: c[k] for k in ("effort", "budget", "accepted", "attempts",
                                        "length_finishes", "completion_tokens")}
                      for c in rec["cells"]], indent=1))


if __name__ == "__main__":
    main()
