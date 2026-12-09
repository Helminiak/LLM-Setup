#!/usr/bin/env python3
"""Rank arms by useful engineering productivity, and refuse to compare incomparable runs.

Primary metric is accepted engineering tasks per elapsed hour, as the owner specified — not tokens
per second. A faster arm that accepts fewer tasks ranks lower, which is the whole point.

The comparability guard matters as much as the ranking: two runs on different suites, different
repeat counts or different max_tokens are not a comparison, and averaging them would manufacture a
result. Runs that fail the guard are listed separately, never mixed into the ranking.
"""
import argparse
import glob
import json
import os
import sys

ROOT = os.environ.get("CAMPAIGN_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STATE = os.environ.get("CAMPAIGN_STATE") or os.path.join(
    ROOT, "results", "dual-gpu-ab-2026-12-07", "experiments")


def load_runs(pattern):
    runs = []
    for p in sorted(glob.glob(os.path.join(STATE, pattern))):
        if p.endswith(".state.json") or p.endswith(".log"):
            continue
        try:
            d = json.load(open(p))
        except Exception:
            continue
        if "summary" not in d:
            continue
        d["_path"] = p
        runs.append(d)
    return runs


def signature(run):
    """What makes two runs comparable: the same tasks, the same repeat count, the same token
    budgets. Deliberately NOT the artifacts — a different engram, adapter or quantisation IS the
    treatment. Including them would exclude exactly the comparisons the campaign exists to make.
    Artifact identity is reported as a column instead, so a difference stays visible.
    """
    tasks = sorted({row["id"] for row in run.get("rows", []) if "id" in row})
    budgets = tuple(sorted({(row["id"], row.get("max_tokens")) for row in run.get("rows", [])
                            if "id" in row}))
    spec = run.get("spec") or {}
    return {
        "tasks": len(tasks),
        "task_hash": hash(tuple(tasks)),
        "repeats": run.get("repeats"),
        "budgets": hash(budgets),
        "suite": (spec.get("suite") or "").split("/")[-1],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pattern", default="exp-*.json")
    ap.add_argument("--baseline", default="exp-02-effort-xhigh")
    a = ap.parse_args()
    runs = load_runs(a.pattern)
    if not runs:
        print(f"no completed runs in {STATE} matching {a.pattern}")
        return 0

    sigs = {}
    for r in runs:
        sigs.setdefault(json.dumps(signature(r), sort_keys=True), []).append(r)
    comparable = max(sigs.values(), key=len) if sigs else []
    excluded = [r for r in runs if r not in comparable]

    def row(r):
        s = r["summary"]
        return {
            "arm": s.get("arm"),
            "accepted": s.get("accepted"),
            "attempted": s.get("attempted_acceptance"),
            "first_pass": s.get("first_pass_rate"),
            "acc_per_h": s.get("accepted_per_hour"),
            "reason_per_acc": s.get("reasoning_per_accepted"),
            "tokens_per_acc": s.get("tokens_per_accepted"),
            "trunc": s.get("truncations"),
            "errors": s.get("errors"),
            "distinct": r.get("distinct_outputs"),
            "engram": ((r.get("spec") or {}).get("artifacts") or {}).get("ple", "")[:8],
            "adapter": "yes" if (r.get("spec") or {}).get("adapter") else "no",
        }

    comparable.sort(key=lambda r: (r["summary"].get("accepted_per_hour") or 0), reverse=True)
    cols = ["arm", "accepted", "attempted", "first_pass", "acc_per_h", "reason_per_acc",
            "tokens_per_acc", "trunc", "errors", "distinct", "engram", "adapter"]
    print(f"comparable runs: {len(comparable)}")
    print("".join(f"{c:>16}" for c in cols))
    base = None
    for r in comparable:
        d = row(r)
        if d["arm"] == a.baseline:
            base = d
        print("".join(f"{str(d[c]) if d[c] is not None else '-':>16}" for c in cols))
    if base and base.get("acc_per_h"):
        print(f"\nrelative to {a.baseline} ({base['acc_per_h']} accepted/h):")
        for r in comparable:
            d = row(r)
            if d["arm"] == a.baseline or not d.get("acc_per_h"):
                continue
            ratio = d["acc_per_h"] / base["acc_per_h"]
            print(f"  {d['arm']:<28} {ratio:5.2f}x   "
                  f"reasoning/accepted {d['reason_per_acc']} vs {base['reason_per_acc']}")
    if excluded:
        print(f"\nexcluded from ranking ({len(excluded)}) — different suite, repeats or token budgets:")
        for r in excluded:
            print(f"  {r['summary'].get('arm')}: {signature(r)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
