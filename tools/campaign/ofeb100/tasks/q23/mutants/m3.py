# violates: known_side_sufficiency
WINDOW_NS = 10_000_000_000


def assess(payload):
    cutoff = payload["decision_time_ns"]

    def available(row):
        return (
            cutoff - WINDOW_NS <= row["event_time_ns"] <= cutoff
            and row["recv_time_ns"] <= cutoff
        )

    snapshot = payload["structure"]
    low, high = payload["opening_range_ticks"]
    structure = "unknown"
    if snapshot is not None and available(snapshot):
        price = snapshot["price_ticks"]
        if price >= high + 2:
            structure = "long"
        elif price <= low - 2:
            structure = "short"
        else:
            structure = "neutral"

    totals = {"buy": 0, "sell": 0, "unknown": 0}
    seen = set()
    for row in payload["tape"]:
        if row["event_id"] in seen or not available(row):
            continue
        seen.add(row["event_id"])
        if row["side"] in totals:
            totals[row["side"]] += row["contracts"]
    known = totals["buy"] + totals["sell"]
    delta = totals["buy"] - totals["sell"]

    if known + totals["unknown"] < 20:
        tape = "unknown"
    elif delta >= 5:
        tape = "long"
    elif delta <= -5:
        tape = "short"
    else:
        tape = "neutral"

    decision = "abstain"
    if "unknown" in (structure, tape):
        reason = "missing_evidence"
    elif "neutral" in (structure, tape):
        reason = "neutral_evidence"
    elif structure != tape:
        reason = "opposed"
    else:
        decision, reason = structure, "aligned"

    return {
        "structure": structure,
        "tape": tape,
        "known_contracts": known,
        "delta_contracts": delta,
        "decision": decision,
        "reason": reason,
    }
