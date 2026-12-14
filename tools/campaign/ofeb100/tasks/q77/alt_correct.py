"""Alternative correct implementation: sort-based families and a gcd-reduced odds fold.

Deliberately unlike `reference.py`: admissibility is a separate predicate, each family is sorted
and its head taken, the odds are folded as a reduced (numerator, denominator) pair with
`math.gcd`, and the direction is decided by cross-multiplication before the floor is taken with
`divmod`.
"""
import math


def _tag(source, max_age):
    """Rule 2, first failing test wins; None means admissible."""
    if source["age_ms"] > max_age:
        return "stale"
    if source["accuracy_bps"] == 5000:
        return "uninformative"
    return None


def _ratio(acc, vote):
    return (acc, 10000 - acc) if vote > 0 else (10000 - acc, acc)


def _verdict(action, reason, counted, excluded, direction=None, confidence=None):
    return {"action": action, "reason": reason, "direction": direction,
            "confidence_bps": confidence, "counted_families": counted,
            "excluded": sorted(excluded)}


def combine_signals(payload):
    sources = payload["sources"]
    max_age = payload["max_age_ms"]

    bad = sorted(x["source_id"] + ":invalid_accuracy" for x in sources
                 if not 5000 <= x["accuracy_bps"] <= 9999)
    if bad:
        return _verdict("reject", "invalid_source", 0, bad)

    notes = []
    live = []
    for x in sources:
        why = _tag(x, max_age)
        if why is None:
            live.append(x)
        else:
            notes.append(x["source_id"] + ":" + why)

    groups = {}
    for x in live:
        groups.setdefault(x["dependency"], []).append(x)
    heads = {}
    for dep, members in groups.items():
        members.sort(key=lambda s: (-s["accuracy_bps"], s["source_id"]))
        heads[dep] = members[0]
        for dropped in members[1:]:
            notes.append(dropped["source_id"] + ":shadowed")

    speakers = [heads[dep] for dep in heads if heads[dep]["vote"] != 0]
    counted = len(speakers)
    if counted < payload["min_families"]:
        return _verdict("abstain", "insufficient_sources", counted, notes)

    num = den = 1
    for x in speakers:
        a, b = _ratio(x["accuracy_bps"], x["vote"])
        num, den = num * a, den * b
        g = math.gcd(num, den)
        num, den = num // g, den // g
    if num == den:
        return _verdict("abstain", "no_net_evidence", counted, notes)

    up = num > den
    strong, weak = (num, den) if up else (den, num)
    whole, _ = divmod(10000 * strong, strong + weak)
    if whole < payload["min_confidence_bps"]:
        return _verdict("abstain", "below_threshold", counted, notes)
    return _verdict("enter", "combined", counted, notes, "up" if up else "down", whole)
