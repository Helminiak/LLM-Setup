# violates: failsafe_on_stale_or_unknown
# On a conflict the response says abstain/conflict but still reports the other events' fills,
# position, notional and corrections, leaving a partially applied ledger.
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
    conflict = False
    for event_id in sorted(groups):
        candidates = groups[event_id]
        revision = max(r["revision"] for r in candidates)
        candidates = [r for r in candidates if r["revision"] == revision]
        authority = max(r["authoritative"] for r in candidates)
        candidates = [r for r in candidates if r["authoritative"] == authority]
        if len(candidates) != 1:
            conflict = True
            continue
        winners.append(candidates[0])

    winners.sort(key=lambda r: (r["event_time_ns"], r["event_id"]))
    fills = [{
        "event_id": r["event_id"],
        "event_time_ns": r["event_time_ns"],
        "side": r["side"],
        "qty": r["qty"],
        "price_ticks": r["price_ticks"],
    } for r in winners]
    result = {
        "fills": fills,
        "position_qty": sum(r["side"] * r["qty"] for r in winners),
        "signed_notional_ticks": sum(r["side"] * r["qty"] * r["price_ticks"] for r in winners),
        "corrections_applied": sum(r["authoritative"] for r in winners),
        "duplicates_ignored": duplicates,
    }
    if conflict:
        return {"state": "abstain", "reason": "conflict", **result}
    return {"state": "ok", "reason": "none", **result}
