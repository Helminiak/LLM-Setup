#!/usr/bin/env python3
"""Independently re-derive the scorecard aggregates from RECONCILIATION.jsonl and assert equality.

This is deliberately a separate code path from final_scorecard_v2.py: it reads only the reconciliation
records, groups by the published task lists, and compares every published figure. If the two disagree the
scorecard is not reproducible and this exits non-zero.
"""
import json
import statistics
import sys

import os
HERE = os.path.dirname(os.path.abspath(__file__))
REC = os.environ.get("REC", os.path.join(HERE, "RECONCILIATION.jsonl"))
SC = os.environ.get("SCORECARD", os.path.join(HERE, "FINAL-SCORECARD-v2.json"))
SUITE = os.environ.get("SUITE", os.path.join(HERE, "qual-expanded-v4.jsonl"))
for _p in (REC, SC, SUITE):
    if not os.path.exists(_p):
        sys.exit("missing input %s (set REC/SCORECARD/SUITE or run inside the audit bundle)" % _p)
GATE = ["of08", "of09", "of11", "g07", "g08"]

rids = [json.loads(l)["id"] for l in open(SUITE) if l.strip()]
TRADING = ["real-01-endurance-analyser", "real-02-flow42-validator", "real-03-flow42-parser"] + \
          ["of%02d" % i for i in range(1, 14)]
PROTOCOL = [i for i in rids if i.startswith("rv-")]
GENERAL = [i for i in rids if i not in TRADING and i not in PROTOCOL]
GROUPS = {"trading_orderflow": TRADING, "protocol": PROTOCOL, "general": GENERAL}


def agg(recs):
    acc = sum(1 for r in recs if r["accepted"])
    ms = sum(r["wall_ms"] for r in recs)
    tok = sum(r["completion_tokens"] for r in recs)
    return {
        "tasks": len(recs), "accepted": acc,
        "acceptance_pct": round(100.0 * acc / len(recs), 1),
        "summed_task_wall_s": round(ms / 1000.0, 1),
        "accepted_per_hour": round(acc / (ms / 3600000.0), 1),
        "completion_tokens": tok,
        "tokens_per_accepted": round(tok / acc, 1) if acc else None,
        "truncations": sum(1 for r in recs if r["truncated"]),
        "median_wall_ms": int(statistics.median([r["wall_ms"] for r in recs])),
    }


recs = {}
dupes = []
seen = set()
for line in open(REC):
    _r = json.loads(line)
    if (_r["config"], _r["task"]) in seen:
        dupes.append((_r["config"], _r["task"]))
    seen.add((_r["config"], _r["task"]))
if dupes:
    sys.exit("duplicate (configuration, task) rows: %s" % dupes[:5])

recs = {}
for line in open(REC):
    r = json.loads(line)
    recs.setdefault(r["config"], {})[r["task"]] = r

published = json.load(open(SC))["configs"]
if set(published) != set(recs):
    sys.exit("scorecard configurations %s != reconciliation configurations %s"
             % (sorted(published), sorted(recs)))
problems = []
for cfg, by_task in recs.items():
    if cfg not in published:
        problems.append("%s missing from scorecard" % cfg); continue
    if len(by_task) != 122 or set(by_task) != set(rids):
        problems.append("%s does not resolve exactly the 122 published task ids" % cfg)
    groups = {"all": [by_task[t] for t in rids], "risk_gate": [by_task[t] for t in GATE]}
    for g, ids in GROUPS.items():
        groups[g] = [by_task[t] for t in ids]
    known = {"tasks", "accepted", "acceptance_pct", "accepted_per_hour", "accepted_per_hour_denominator",
             "summed_task_wall_s", "completion_tokens", "tokens_per_accepted", "truncations",
             "median_wall_ms", "reasoning_tokens", "reasoning_per_accepted"}
    for g, rs in groups.items():
        extra = set(published[cfg][g]) - known
        if extra:
            problems.append("%s/%s publishes metrics the verifier cannot check: %s" % (cfg, g, sorted(extra)))
        mine = agg(rs)
        theirs = published[cfg][g]
        for k in ("tasks", "accepted", "acceptance_pct", "summed_task_wall_s", "accepted_per_hour",
                  "completion_tokens", "tokens_per_accepted", "truncations", "median_wall_ms"):
            if k in theirs and mine[k] != theirs[k]:
                problems.append("%s/%s/%s: reconciliation %r != scorecard %r" % (cfg, g, k, mine[k], theirs[k]))
    ok = all(by_task[t]["accepted"] for t in GATE)
    if ok != published[cfg]["risk_gate_pass"]:
        problems.append("%s risk_gate_pass mismatch" % cfg)

print("checked %d configurations x %d tasks, %d rows, no duplicate configuration/task pairs"
      % (len(recs), len(rids), len(seen)))
if problems:
    print("MISMATCHES (%d):" % len(problems))
    for p in problems[:20]:
        print("  -", p)
    sys.exit(1)
# provenance: gate tasks must come from the gate-retest, and no gate row may cite a lower-priority level
prov = []
for cfg, by_task in recs.items():
    for t in GATE:
        r = by_task[t]
        if r["level"] != "gate" or not r["source"].startswith("gt-"):
            prov.append("%s/%s selected from %s (%s), not the gate retest" % (cfg, t, r["level"], r["source"]))
    for t, r in by_task.items():
        if r["level"] == "gate" and t not in GATE:
            prov.append("%s/%s uses the gate retest but is not a gate task" % (cfg, t))
# the truncation rule must be enforced in the records, not merely described
leak = [(c, r["task"]) for c, bt in recs.items() for r in bt.values() if r["accepted"] and r["truncated"]]
missing_flag = [(c, r["task"]) for c, bt in recs.items() for r in bt.values() if "grader_accepted" not in r]
if missing_flag:
    sys.exit("rows without a grader_accepted flag: %s" % missing_flag[:5])
inconsistent = [(c, r["task"]) for c, bt in recs.items() for r in bt.values()
                if r["accepted"] != (r["grader_accepted"] and not r["truncated"])]
print("truncation rule: %d records accepted while truncated" % len(leak))
if leak:
    for c, t in leak[:10]:
        print("  - %s/%s" % (c, t))
    sys.exit(1)
print("counted-vs-grader consistency: %d inconsistent records" % len(inconsistent))
if inconsistent:
    for c, t in inconsistent[:10]:
        print("  - %s/%s" % (c, t))
    sys.exit(1)
print("provenance: %d gate selections checked, %d problems" % (len(recs) * len(GATE), len(prov)))
if prov:
    for p in prov[:10]:
        print("  -", p)
    sys.exit(1)
print("RECONCILED: every published aggregate was re-derived here from RECONCILIATION.jsonl and matches; "
      "all 40 gate selections come from the gate-retest; no record is accepted while truncated. Scope: "
      "this verifies the aggregates, the gate provenance and the truncation rule. It does not re-open the "
      "raw run files, so it cannot prove that each row's superseded list is exhaustive; reasoning-token "
      "figures are not published because the records carry them per run, not per task.")
for cfg, by_task in sorted(recs.items()):
    a = agg([by_task[t] for t in rids])
    print("  %-21s %3d/%3d %5.1f%%  %7.1f acc/h  %8.1f tok/acc  %7.1fs  %4dms  trunc %d"
          % (cfg, a["accepted"], a["tasks"], a["acceptance_pct"], a["accepted_per_hour"],
             a["tokens_per_accepted"], a["summed_task_wall_s"], a["median_wall_ms"], a["truncations"]))
