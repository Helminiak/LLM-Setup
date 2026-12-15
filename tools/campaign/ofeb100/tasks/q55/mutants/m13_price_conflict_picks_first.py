# violates: failsafe_on_stale_or_unknown
# A same-rank pair differing only in price_ticks is accepted by picking the first candidate
# instead of abstaining as the contract requires.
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
            ignore_price = {tuple((k, r[k]) for k in FIELDS if k != "price_ticks") for r in candidates}
            if len(ignore_price) == 1:
                winners.append(candidates[0])
                continue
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
