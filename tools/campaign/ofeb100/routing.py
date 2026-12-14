#!/usr/bin/env python3
"""Capability-based lane selection for OFEB-100 benchmark execution.

This is the whole implementation the owner approved: read the retained paired
qualification results, return the lane a task may run on, and say why. It runs no
inference, loads nothing, and never chooses a lane for a task with no retained paired
result - seven tasks are not a routing table for a hundred.

Deliberately not a scheduler: it answers one question per call and the caller records
the answer in the existing task admission receipt.

    python3 routing.py q08 q09 q77
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "ROUTING-CAPABILITY.json")


def load(path=TABLE):
    with open(path) as fh:
        return json.load(fh)


def choose(task, table=None, available=("gpu0", "gpu1"), tie_seconds=0.20):
    """Return (lane, basis). lane is 'gpu0', 'gpu1' or 'delegation'."""
    table = table or load()
    rec = (table.get("tasks") or {}).get(task)
    if not rec:
        return "delegation", ("no retained paired result for this task; rule 3 - DeepSeek "
                              "delegation or the existing bounded escalation route")
    g0, g1 = rec.get("gpu0") or {}, rec.get("gpu1") or {}
    p0 = g0.get("verdict") == "pass"
    p1 = g1.get("verdict") == "pass"
    if p0 and not p1:
        return "gpu0", "only gpu0 passed (rule 1)"
    if p1 and not p0:
        return "gpu1", "only gpu1 passed (rule 1)"
    if not (p0 or p1):
        return "delegation", "neither local lane passed (rule 3)"
    # both passed: wall seconds first, then tokens inside the tie band, then availability
    s0, s1 = g0.get("seconds"), g1.get("seconds")
    if s0 is None or s1 is None:
        cand = [l for l in ("gpu0", "gpu1") if l in available] or ["delegation"]
        return cand[0], "both passed; timings incomplete, chose by availability"
    fast, slow = ("gpu0", "gpu1") if s0 <= s1 else ("gpu1", "gpu0")
    gap = abs(s0 - s1) / max(s0, s1)
    if gap >= tie_seconds and fast in available:
        return fast, ("both passed; %s is %.1fx faster on measured wall seconds (rule 2)"
                      % (fast, max(s0, s1) / min(s0, s1)))
    t0 = g0.get("completion_tokens") or 0
    t1 = g1.get("completion_tokens") or 0
    cheap = "gpu0" if t0 <= t1 else "gpu1"
    if gap < tie_seconds and cheap in available:
        return cheap, ("both passed within the %.0f%% time band; %s used fewer completion "
                       "tokens (rule 2 tie-break)" % (tie_seconds * 100, cheap))
    for lane in (fast, cheap):
        if lane in available:
            return lane, "both passed; preferred lane busy, using the other available lane"
    return "delegation", "both lanes passed historically but neither is available; rule 3"


def main(argv):
    table = load()
    for task in argv:
        lane, basis = choose(task, table)
        print("%-6s %-11s %s" % (task, lane, basis))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
