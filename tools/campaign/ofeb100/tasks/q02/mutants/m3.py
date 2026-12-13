def solve(events, snapshots, decision_time_ns):
    # Plausible reconnect defect: replays identical sequence copies as separate quantity.
    es = sorted([e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns], key=lambda e: e["seq"])
    qty = {}
    for e in es:
        if e["kind"] in ("add", "modify"):
            key = (e["side"], e["price_tick"])
            qty[key] = qty.get(key, 0) + e["qty"]
    return {"status": "complete", "last_seq": es[-1]["seq"], "duplicate_count": 0, "sessions": sorted({e.get("session_id") for e in es}), "bids": [[p, q] for (s, p), q in sorted(qty.items()) if s == "B"], "asks": [[p, q] for (s, p), q in sorted(qty.items()) if s == "A"]}
