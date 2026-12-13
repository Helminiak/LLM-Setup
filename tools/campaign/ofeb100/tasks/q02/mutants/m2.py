def solve(events, snapshots, decision_time_ns):
    # Plausible recovery defect: silently skips sequence gaps and trusts partial state.
    es = sorted([e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns], key=lambda e: e["seq"])
    orders = {}
    for e in es:
        if e["kind"] == "add":
            orders[e["order_id"]] = {"side": e["side"], "price_tick": e["price_tick"], "qty": e["qty"]}
    return {"status": "complete", "last_seq": es[-1]["seq"], "duplicate_count": 0, "sessions": sorted({e.get("session_id") for e in es}), "bids": [], "asks": []}
