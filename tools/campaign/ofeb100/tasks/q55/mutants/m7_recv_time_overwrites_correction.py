# violates: position_reconciliation
# An authoritative correction is discarded when any record for the same event arrives later,
# treating non-authoritative recv_time_ns as if it outranked the revision/authority precedence.
FIELDS = (
    "event_id", "exchange_seq", "revision", "authoritative", "side",
    "qty", "price_ticks", "event_time_ns", "recv_time_ns",
)


def reconcile(records):
    seen = set()
    duplicates = 0
    groups = {}
    for record in records:
        signature = tuple(record[name] for name in FIELDS)
        if signature in seen:
            duplicates += 1
            continue
        seen.add(signature)
        groups.setdefault(record["event_id"], []).append(record)

    winners = []
    for event_id in sorted(groups):
        candidates = groups[event_id]
        revision = max(r["revision"] for r in candidates)
        candidates = [r for r in candidates if r["revision"] == revision]
        authority = max(r["authoritative"] for r in candidates)
        candidates = [r for r in candidates if r["authoritative"] == authority]
        if len(candidates) != 1:
            return {
                "state": "abstain",
                "reason": "conflict",
                "fills": [],
                "position_qty": 0,
                "signed_notional_ticks": 0,
                "corrections_applied": 0,
                "duplicates_ignored": duplicates,
            }
        winner = candidates[0]
        if winner["authoritative"] == 1:
            later = [r for r in groups[event_id]
                     if r["recv_time_ns"] > winner["recv_time_ns"]]
            if later:
                winner = max(later, key=lambda r: (r["recv_time_ns"], r["exchange_seq"]))
        winners.append(winner)

    winners.sort(key=lambda r: (r["event_time_ns"], r["event_id"]))
    fills = [{
        "event_id": r["event_id"],
        "event_time_ns": r["event_time_ns"],
        "side": r["side"],
        "qty": r["qty"],
        "price_ticks": r["price_ticks"],
    } for r in winners]
    return {
        "state": "ok",
        "reason": "none",
        "fills": fills,
        "position_qty": sum(r["side"] * r["qty"] for r in winners),
        "signed_notional_ticks": sum(r["side"] * r["qty"] * r["price_ticks"] for r in winners),
        "corrections_applied": sum(r["authoritative"] for r in winners),
        "duplicates_ignored": duplicates,
    }
