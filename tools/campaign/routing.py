#!/usr/bin/env python3
"""Task-level routing table from the campaign's own arm records.

The question this answers is not "which model is best" but "which qualified lane should take this
kind of task". It reads records, never re-grades, and refuses an arm that had grader refusals or
fewer than 4 attempts on a task (an n of 1 or 2 per task is not a routing signal).

  routing.py --arms basalt-high-b16384-r24 exp-31-mtp-patched-v3
"""
import argparse
import glob
import json
import os
import sys

# derived, not hard-coded: these scripts live in <repo>/tools/campaign/, so the repo root is two
# levels up. CAMPAIGN_ROOT overrides it for an out-of-tree run.
ROOT = os.environ.get("CAMPAIGN_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXP = os.path.join(ROOT, "results/dual-gpu-ab-2026-12-07/experiments")


def load(label):
    cands = sorted(glob.glob(os.path.join(EXP, label + "-*.json")))
    if not cands:
        sys.exit(f"no record for {label}")
    rec = json.load(open(cands[-1]))
    rows = rec.get("rows") or []
    bad = [r for r in rows if "hidden suite not pinned" in " ".join(r.get("check_tail") or [])]
    if bad:
        sys.exit(f"{label}: {len(bad)} grader refusals; not usable for routing")
    per = {}
    for r in rows:
        t = r["id"]
        a = per.setdefault(t, {"n": 0, "acc": 0, "wall": []})
        a["n"] += 1
        a["wall"].append(r.get("wall_ms") or 0)
        if r.get("accepted"):
            a["acc"] += 1
    for t, a in per.items():
        a["p50_ms"] = sorted(a["wall"])[len(a["wall"]) // 2]
    s = rec.get("summary") or {}
    return {"label": label, "per": per, "accepted": s.get("accepted"), "n": len(rows),
            "acc_per_h": s.get("accepted_per_hour"), "tok_per_acc": s.get("tokens_per_accepted"),
            "exp_req_per_h": (s.get("accepted_per_hour") or 0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True)
    a = ap.parse_args()
    arms = [load(x) for x in a.arms]
    tasks = sorted({t for arm in arms for t in arm["per"]})
    print(f"{'task':<20}" + "".join(f"{x['label'][:26]:>28}" for x in arms))
    for t in tasks:
        cells = []
        for arm in arms:
            d = arm["per"].get(t)
            cells.append(f"{d['acc']}/{d['n']}  {d['p50_ms']/1000:.1f}s          " if d else "--")
        print(f"{t:<20}" + "".join(f"{c:>28}" for c in cells))
    print()
    for arm in arms:
        print(f"{arm['label']:<34} {arm['accepted']}/{arm['n']}  "
              f"{arm['acc_per_h']}/h  tok/acc {arm['tok_per_acc']}")
    print("\nrouting (highest accepted/n per task among arms with n>=4; tie broken by lower p50):")
    for t in tasks:
        cands = [(arm["per"][t]["acc"] / arm["per"][t]["n"], -arm["per"][t]["p50_ms"], arm["label"])
                 for arm in arms if t in arm["per"] and arm["per"][t]["n"] >= 4]
        if not cands:
            print(f"  {t:<20} insufficient n")
            continue
        best = max(cands)
        print(f"  {t:<20} -> {best[2]} ({int(best[0]*4)}/{int(best[0]*4) if best[0] in (0, 1) else 4}"
              f", p50 {-best[1]/1000:.1f}s)")


if __name__ == "__main__":
    main()
