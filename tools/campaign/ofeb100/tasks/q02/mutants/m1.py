def solve(events, snapshots, decision_time_ns):
    # Plausible lookahead defect: event time is used instead of receive time.
    eligible = [e for e in events if e.get("event_time_ns", 0) <= decision_time_ns]
    eligible.sort(key=lambda e: e["seq"])
    orders = {}
    for e in eligible:
        if e["kind"] == "add":
            orders[e["order_id"]] = {"side": e["side"], "price_tick": e["price_tick"], "qty": e["qty"]}
        elif e["kind"] == "modify" and e["order_id"] in orders:
            orders[e["order_id"]] = {"side": e["side"], "price_tick": e["price_tick"], "qty": e["qty"]}
    return {"status": "complete", "last_seq": eligible[-1]["seq"], "duplicate_count": 0, "sessions": sorted({e.get("session_id") for e in eligible}), "bids": [[p, sum(o["qty"] for o in orders.values() if o["side"] == "B" and o["price_tick"] == p)] for p in sorted({o["price_tick"] for o in orders.values() if o["side"] == "B"})], "asks": [[p, sum(o["qty"] for o in orders.values() if o["side"] == "A" and o["price_tick"] == p)] for p in sorted({o["price_tick"] for o in orders.values() if o["side"] == "A"})]}
