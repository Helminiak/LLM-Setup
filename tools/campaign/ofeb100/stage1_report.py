#!/usr/bin/env python3
"""Emit the OFEB-100 Stage 1 readiness report from the manifest and the validation receipts.

Reports, separately as the programme requires: quantitative correctness, market microstructure, statistical
validity, execution engineering, risk-critical acceptance, and infrastructure/defect history. Stage 1 is
authoring, so these are readiness figures for the assignment bank — no model has been run — and the report says
so rather than implying a measured score.

Usage: python3 tools/campaign/ofeb100/stage1_report.py [--json]
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(ROOT, "MANIFEST.json")
TASKS = os.path.join(ROOT, "tasks")

GROUPS = {
    "market microstructure (Q01-Q10)": ["q%02d" % i for i in range(1, 11)],
    "statistical validity (Q11-Q12)": ["q11", "q12"],
    "decision integrity (Q13-Q14)": ["q13", "q14"],
    "execution engineering and capital protection (Q15-Q16)": ["q15", "q16"],
    "validation (Q17-Q18)": ["q17", "q18"],
    "system integration (Q19-Q20)": ["q19", "q20"],
}
ACCEPTED = {"INDEPENDENTLY_SOLVED", "PROVISIONALLY_ACCEPTED"}


def count(rows, pred):
    n = 0
    for r in rows:
        if pred(r):
            n += 1
    return n


def task_stats(q):
    d = os.path.join(TASKS, q)
    cases = 0
    cp = os.path.join(d, "cases.json")
    if os.path.isfile(cp):
        c = json.load(open(cp))
        cases = len(c["cases"] if isinstance(c, dict) else c)
    mutants = len(glob.glob(os.path.join(d, "mutants", "m*.py")))
    fixtures = len(glob.glob(os.path.join(d, "fixtures", "*.json")))
    return {"cases": cases, "mutants": mutants, "fixtures": fixtures}


def main():
    m = json.load(open(MANIFEST))
    tasks = m["tasks"]
    rows = []
    for q in sorted(tasks):
        t = tasks[q]
        s = task_stats(q)
        rows.append({"task": q, "state": t["state"], "risk": bool(t.get("risk_critical")),
                     "author": t.get("author"), "domain": t.get("domain"),
                     "invariants": len(t.get("invariants") or []), **s,
                     "note": t.get("reason") or t.get("note") or ""})

    accepted = [r for r in rows if r["state"] in ACCEPTED]
    rejected = [r for r in rows if r["state"] == "REJECTED"]
    pending = [r for r in rows if r["state"] not in ACCEPTED and r["state"] != "REJECTED"]
    risk = [r for r in rows if bool(r["risk"])]
    risk_acc = [r for r in risk if r["state"] in ACCEPTED]

    out = {
        "programme": "OFEB-100 stage 1",
        "assignments": len(rows),
        "accepted_independently": len(accepted),
        "rejected": len(rejected),
        "pending": len(pending),
        "risk_critical": len(risk),
        "risk_critical_accepted": len(risk_acc),
        "total_cases": sum(int(r["cases"]) for r in rows),
        "total_mutants": sum(int(r["mutants"]) for r in rows),
        "model_runs": 0,
        "note": "authoring stage: these are assignment-bank readiness figures, not a measured model score",
        "groups": {},
        "rows": rows,
    }
    for name, ids in GROUPS.items():
        sub = [r for r in rows if r["task"] in ids]
        out["groups"][name] = {
            "assignments": len(sub),
            "accepted": count(sub, lambda r: r["state"] in ACCEPTED),
            "rejected": count(sub, lambda r: r["state"] == "REJECTED"),
            "pending": count(sub, lambda r: r["state"] not in ACCEPTED and r["state"] != "REJECTED"),
        }

    if "--json" in sys.argv:
        print(json.dumps(out, indent=1))
        return 0

    print("OFEB-100 STAGE 1 — readiness report")
    print("=" * 78)
    print("%-5s %-20s %-6s %-6s %-8s %-6s %s" % ("task", "state", "risk", "cases", "fixtures", "mut", "note"))
    for r in rows:
        print("%-5s %-20s %-6s %-6d %-8d %-6d %s" % (
            str(r["task"]), str(r["state"]), "RISK" if r["risk"] else "-", int(str(r["cases"])),
            int(str(r["fixtures"])), int(str(r["mutants"])),
            (str(r["note"])[:44] + "...") if len(str(r["note"])) > 47 else str(r["note"])))
    print()
    print("By subject area")
    for name, g in out["groups"].items():
        print("  %-56s %d/%d accepted, %d rejected, %d pending" % (
            name, g["accepted"], g["assignments"], g["rejected"], g["pending"]))
    print()
    print("Totals: %d assignments, %d independently accepted, %d rejected, %d pending; "
          "%d distinct cases, %d defective implementations" % (
              out["assignments"], out["accepted_independently"], out["rejected"], out["pending"],
              out["total_cases"], out["total_mutants"]))
    print("Risk-critical: %d of %d accepted. Model runs: %d (authoring stage)" % (
        out["risk_critical_accepted"], out["risk_critical"], out["model_runs"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
