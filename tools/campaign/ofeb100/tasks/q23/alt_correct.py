from collections import Counter


def assess(payload):
    end = payload["decision_time_ns"]
    start = end - 10_000_000_000
    snapshot = payload["structure"]
    signed_structure = None
    if snapshot and start <= snapshot["event_time_ns"] <= end >= snapshot["recv_time_ns"]:
        lower, upper = payload["opening_range_ticks"]
        mark = snapshot["price_ticks"]
        signed_structure = int(mark - upper >= 2) - int(lower - mark >= 2)

    eligible = {
        trade["event_id"]: (trade["side"], trade["contracts"])
        for trade in payload["tape"]
        if start <= trade["event_time_ns"] <= end >= trade["recv_time_ns"]
    }
    lots = Counter()
    for side, contracts in eligible.values():
        lots[side] += contracts

    known = lots["buy"] + lots["sell"]
    delta = lots["buy"] - lots["sell"]
    signed_tape = None if known < 20 else int(delta >= 5) - int(delta <= -5)
    labels = {-1: "short", 0: "neutral", 1: "long", None: "unknown"}

    reason = "aligned"
    if signed_structure != signed_tape:
        reason = "opposed"
    if 0 in (signed_structure, signed_tape):
        reason = "neutral_evidence"
    if None in (signed_structure, signed_tape):
        reason = "missing_evidence"

    return dict(
        structure=labels[signed_structure],
        tape=labels[signed_tape],
        known_contracts=known,
        delta_contracts=delta,
        decision=labels[signed_structure] if reason == "aligned" else "abstain",
        reason=reason,
    )
