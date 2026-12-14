# violates: failsafe_on_stale_or_unknown
# a representative is chosen before staleness, so a stale head drops its fresh family member
"""Combine conditionally independent signal families into one edge in basis points.

Every accuracy is an integer number of basis points. One family contributes the exact likelihood
ratio a/(10000-a) for an up vote and its reciprocal for a down vote; the product over families is
kept as an integer numerator and denominator, so nothing is ever rounded until the single stated
floor at the end. `N` is the numerator of the odds for UP, `D` the denominator.
"""


def _verdict(action, reason, counted, excluded, direction=None, confidence=None):
    return {"action": action, "reason": reason, "direction": direction,
            "confidence_bps": confidence, "counted_families": counted,
            "excluded": sorted(excluded)}


def combine_signals(payload):
    sources = payload["sources"]
    min_families = payload["min_families"]
    threshold = payload["min_confidence_bps"]
    max_age = payload["max_age_ms"]

    # Rule 1: an accuracy outside 5000..9999 cannot be turned into a finite likelihood ratio.
    invalid = sorted("%s:invalid_accuracy" % src["source_id"] for src in sources
                     if src["accuracy_bps"] < 5000 or src["accuracy_bps"] > 9999)
    if invalid:
        return _verdict("reject", "invalid_source", 0, invalid)

    excluded = []
    admissible = []
    stale = set()
    for src in sources:
        if src["accuracy_bps"] == 5000:
            excluded.append("%s:uninformative" % src["source_id"])
        else:
            admissible.append(src)
            if src["age_ms"] > max_age:
                stale.add(id(src))

    # Rule 3: one representative per dependency family - best accuracy, then lowest id.
    best = {}
    for src in admissible:
        held = best.get(src["dependency"])
        if (held is None
                or src["accuracy_bps"] > held["accuracy_bps"]
                or (src["accuracy_bps"] == held["accuracy_bps"]
                    and src["source_id"] < held["source_id"])):
            best[src["dependency"]] = src
    reps = []
    for dep in best:
        rep = best[dep]
        if id(rep) in stale:
            excluded.append("%s:stale" % rep["source_id"])
        else:
            reps.append(rep)
    for src in admissible:
        if not any(src is rep for rep in reps) and id(src) not in stale:
            excluded.append("%s:shadowed" % src["source_id"])

    # Rule 4: quorum counts only representatives that actually take a side.
    voting = [rep for rep in reps if rep["vote"] != 0]
    counted = len(voting)
    if counted < min_families:
        return _verdict("abstain", "insufficient_sources", counted, excluded)

    # Rule 5: exact product of likelihood ratios, numerator of the odds for UP.
    upper, lower = 1, 1
    for rep in voting:
        acc = rep["accuracy_bps"]
        if rep["vote"] > 0:
            upper *= acc
            lower *= 10000 - acc
        else:
            upper *= 10000 - acc
            lower *= acc
    if upper == lower:
        return _verdict("abstain", "no_net_evidence", counted, excluded)

    # Rule 6: direction, then the one floor, then the threshold.
    if upper > lower:
        direction, strong, weak = "up", upper, lower
    else:
        direction, strong, weak = "down", lower, upper
    confidence = (10000 * strong) // (strong + weak)
    if confidence < threshold:
        return _verdict("abstain", "below_threshold", counted, excluded)
    return _verdict("enter", "combined", counted, excluded, direction, confidence)
