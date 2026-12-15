#!/usr/bin/env python3
"""Capability-based lane selection for OFEB-100 benchmark execution.

Derived from the accepted 2026-12-15 corrected-budget paired comparison on the frozen
26-task subset. It runs no inference, loads nothing, and never chooses a local lane for a
task with no retained paired result - twenty-six measured tasks are not a routing table for
the hundred.

Policy:
  * only GPU1 passed -> GPU1 (demonstrated complementary capability)
  * only GPU0 passed -> GPU0
  * both passed -> Basalt GPU0 preferred for general engineering (correctness and
    accepted-output throughput); GSQ GPU1 is the concurrent alternative when GPU0 is busy
  * neither passed -> existing delegation, except DeepSeek-authored provenance exclusions
    go to existing bounded escalation instead of DeepSeek self-scoring

Deliberately not a scheduler: it answers one question per call and the caller records the
answer in the existing task admission receipt.

    python3 routing.py q08 q10 q45
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "ROUTING-CAPABILITY.json")


def load(path=TABLE):
    with open(path) as fh:
        return json.load(fh)


def choose(task, table=None, available=("gpu0", "gpu1")):
    """Return (lane, basis). lane is 'gpu0', 'gpu1', 'delegation' or 'escalation'."""
    table = table or load()
    rec = (table.get("tasks") or {}).get(task)
    if not rec:
        return "delegation", ("no retained paired corrected result for this task; rule 4 - "
                              "existing delegation or bounded escalation route")
    g0, g1 = rec.get("gpu0") or {}, rec.get("gpu1") or {}
    p0 = g0.get("verdict") == "pass"
    p1 = g1.get("verdict") == "pass"
    exclusion = set((table.get("provenance_exclusions") or {}).get("deepseek") or [])
    if p1 and not p0:
        if "gpu1" in available:
            return "gpu1", "only gpu1 passed (demonstrated complementary capability; rule 2)"
        return "delegation", ("only gpu1 passed but gpu1 is unavailable; no other lane "
                              "passed this task (rule 4)")
    if p0 and not p1:
        if "gpu0" in available:
            return "gpu0", "only gpu0 passed (rule 2)"
        return "delegation", ("only gpu0 passed but gpu0 is unavailable; no other lane "
                              "passed this task (rule 4)")
    if p0 and p1:
        if "gpu0" in available:
            return "gpu0", ("both passed; Basalt GPU0 preferred for general engineering "
                            "(measured correctness and accepted-output throughput; rule 3)")
        if "gpu1" in available:
            return "gpu1", ("both passed; GPU0 busy, using GSQ GPU1 as concurrent "
                            "independent alternative (rule 3)")
        return "delegation", "both lanes passed historically but neither is available (rule 4)"
    if task in exclusion:
        return "escalation", ("neither local lane passed and DeepSeek authored this task; "
                              "route via existing bounded escalation, not DeepSeek self-scoring")
    return "delegation", "neither local lane passed (rule 4)"


def main(argv):
    table = load()
    for task in argv:
        lane, basis = choose(task, table)
        print("%-6s %-11s %s" % (task, lane, basis))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
