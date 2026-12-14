def reconcile(records):
    field_order = ("event_id", "exchange_seq", "revision", "authoritative",
                   "side", "qty", "price_ticks", "event_time_ns", "recv_time_ns")
    unique = []
    signatures = set()
    duplicate_count = 0
    for item in records:
        sig = tuple(item[key] for key in field_order)
        if sig in signatures:
            duplicate_count += 1
        else:
            signatures.add(sig)
            unique.append(item)

    by_id = {}
    for item in unique:
        by_id.setdefault(item["event_id"], []).append(item)

    selected = []
    for event_id, items in by_id.items():
        ranked = sorted(items, key=lambda item: (item["revision"], item["authoritative"]), reverse=True)
        best_rank = (ranked[0]["revision"], ranked[0]["authoritative"])
        same_rank = [item for item in ranked
                     if (item["revision"], item["authoritative"]) == best_rank]
        if len(same_rank) > 1:
            return {"state": "abstain", "reason": "conflict", "fills": [],
                    "position_qty": 0, "signed_notional_ticks": 0,
                    "corrections_applied": 0, "duplicates_ignored": duplicate_count}
        selected.append(same_rank[0])

    selected = sorted(selected, key=lambda item: (item["event_time_ns"], item["event_id"]))
    fills = []
    position = 0
    notional = 0
    corrections = 0
    for item in selected:
        fills.append({key: item[key] for key in
                      ("event_id", "event_time_ns", "side", "qty", "price_ticks")})
        position += item["side"] * item["qty"]
        notional += item["side"] * item["qty"] * item["price_ticks"]
        corrections += item["authoritative"]
    return {"state": "ok", "reason": "none", "fills": fills,
            "position_qty": position, "signed_notional_ticks": notional,
            "corrections_applied": corrections,
            "duplicates_ignored": duplicate_count}
