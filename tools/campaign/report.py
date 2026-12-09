#!/usr/bin/env python3
"""Aggregate every arm record in a campaign directory into one comparable table.

Deliberately dumb: it reads the records the runners wrote and never recomputes an acceptance. A row
without grading (`accepted is None`) is reported as `ungraded`, and an arm whose grading could not
run (the hidden-suite refusal) is refused here too, because pooling it is how a broken grader
becomes a "model result".

  report.py [--dir results/dual-gpu-ab-2026-12-07/experiments] [--json out.json]
"""
import argparse
import collections
import glob
import json
import os

# derived, not hard-coded: these scripts live in <repo>/tools/campaign/, so the repo root is two
# levels up. CAMPAIGN_ROOT overrides it for an out-of-tree run.
ROOT = os.environ.get("CAMPAIGN_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def arm_id(rec):
    return rec.get("arm") or (rec.get("spec") or {}).get("id") or os.path.basename(rec.get("_file", "?"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(ROOT, "results/dual-gpu-ab-2026-12-07/experiments"))
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    out = []
    for f in sorted(glob.glob(os.path.join(a.dir, "*.json"))):
        try:
            rec = json.load(open(f))
        except Exception:
            continue
        rows = rec.get("rows") or []
        if not rows and "summary" not in rec:
            continue
        rec["_file"] = os.path.basename(f)
        per = collections.defaultdict(lambda: [0, 0])
        refusals = 0
        for r in rows:
            per[r["id"]][0] += 1
            if r.get("accepted"):
                per[r["id"]][1] += 1
            tails = " ".join(r.get("check_tail") or [])
            # the grader's own fail path also prints "REFUSED: the hidden suite exited 1"; only the
            # missing-suite refusal means the grading never happened
            if "hidden suite not pinned" in tails:
                refusals += 1
        s = rec.get("summary") or {}
        entry = {
            "file": rec["_file"], "arm": arm_id(rec),
            "lane": (rec.get("spec") or {}).get("lane"),
            "model": os.path.basename((rec.get("spec") or {}).get("model", "")),
            "ple": os.path.basename((rec.get("spec") or {}).get("ple", "")),
            "adapter": ((rec.get("spec") or {}).get("adapter") or {}).get("scale"),
            "nmax": (rec.get("spec") or {}).get("spec_draft_n_max"),
            "effort": (rec.get("spec") or {}).get("reasoning_effort"),
            "budget_note": s.get("budget"),
            "requests": len(rows) or s.get("requests"),
            "errors": s.get("errors"),
            "accepted": s.get("accepted"),
            "attempted": s.get("attempted_acceptance"),
            "truncations": s.get("truncations"),
            "median_wall_ms": s.get("median_wall_ms"),
            "completion_tokens": s.get("completion_tokens"),
            "tokens_per_accepted": s.get("tokens_per_accepted"),
            "accepted_per_hour": s.get("accepted_per_hour"),
            "grader_refusals": refusals,
            "per_task": {k: f"{v[1]}/{v[0]}" for k, v in sorted(per.items())},
            "bench": {k: (rec.get("bench") or {}).get(k) for k in
                      ("decode_tps_median", "draft_accept_rate", "draft_n", "draft_n_accepted")}
            if rec.get("bench") else None,
        }
        out.append(entry)
    # arms whose grading was refused are excluded from any ranking claim
    valid = [e for e in out if not e["grader_refusals"]]

    def rankable(e):
        """A ranking claim needs a complete, graded, full-suite arm: no grader refusal, no
        transport errors, at least 24 attempts and every attempt graded."""
        return (e["grader_refusals"] == 0 and (e["errors"] or 0) == 0
                and (e["requests"] or 0) >= 24 and (e["attempted"] or 0) == e["requests"]
                and len(e["per_task"]) >= 6)
    print(f"{len(out)} records, {len(valid)} with no grader refusals\n")
    hdr = ["arm", "req", "acc", "att", "trunc", "p50 ms", "tok/acc", "acc/h", "bench t/s", "draft"]
    print("{:<34} {:>4} {:>4} {:>4} {:>5} {:>7} {:>8} {:>7} {:>9} {:>6}".format(*hdr))
    for e in out:
        b = e["bench"] or {}
        print("{:<34} {:>4} {:>4} {:>4} {:>5} {:>7} {:>8} {:>7} {:>9} {:>6}".format(
            e["arm"][:34], e["requests"] or "", e["accepted"] or "", e["attempted"] or "",
            e["truncations"] if e["truncations"] is not None else "",
            e["median_wall_ms"] or "", e["tokens_per_accepted"] or "",
            e["accepted_per_hour"] or "",
            round(b["decode_tps_median"], 1) if b.get("decode_tps_median") else "",
            round(b["draft_accept_rate"], 3) if b.get("draft_accept_rate") else ""))
        if e["grader_refusals"]:
            print(f"    ^ INVALID grading: {e['grader_refusals']} attempts refused by the grader")
        print(f"    {e['per_task']}")
    ranked = sorted([e for e in valid if rankable(e)],
                    key=lambda e: (e["accepted"] or 0), reverse=True)
    print("\nrankable full-suite arms (n>=24, every attempt graded, no errors):")
    for e in ranked:
        print(f"  {e['arm']:<34} {e['accepted']}/{e['requests']}  p50 {e['median_wall_ms']} ms  "
              f"{e['accepted_per_hour']}/h  tok/acc {e['tokens_per_accepted']}")
    if not ranked:
        print("  none")
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)
        print(f"\nwritten {a.json}")


if __name__ == "__main__":
    main()
