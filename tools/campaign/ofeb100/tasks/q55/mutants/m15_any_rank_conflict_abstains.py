# violates: position_reconciliation
# Abstains when any lower revision contains a same-rank disagreement, instead of evaluating
# conflict only at the winning revision and authority.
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
        for rev in sorted({r["revision"] for r in candidates}):
            ranked = [r for r in candidates if r["revision"] == rev]
            top_auth = max(r["authoritative"] for r in ranked)
            if len([r for r in ranked if r["authoritative"] == top_auth]) != 1:
                return {
                    "state": "abstain", "reason": "conflict", "fills": [],
                    "position_qty": 0, "signed_notional_ticks": 0,
                    "corrections_applied": 0, "duplicates_ignored": duplicates,
                }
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
        winners.append(candidates[0])

    winners.sort(key=lambda r: (r["event_time_ns"], r["event_id"]))
    fills = [{
        "event_id": r["event_id"],
        "event_time_ns": r["event_time_ns"],
        "side": r["side"],
        "qty": r["qty"],
        "price_ticks": r["price_ticks"],
    } for r in winners]
    position = sum(r["side"] * r["qty"] for r in winners)
    notional = sum(r["side"] * r["qty"] * r["price_ticks"] for r in winners)
    return {
        "state": "ok",
        "reason": "none",
        "fills": fills,
        "position_qty": position,
        "signed_notional_ticks": notional,
        "corrections_applied": sum(r["authoritative"] for r in winners),
        "duplicates_ignored": duplicates,
    }
