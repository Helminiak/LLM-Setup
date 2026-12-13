def solve(events, snapshots, decision_time_ns):
    eligible = []
    for i, e in enumerate(events):
        if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns:
            eligible.append((i, e))
    if not eligible:
        return {"status": "abstain", "reason": "no_data"}
    by_seq = {}
    duplicate_count = 0
    for _, e in eligible:
        seq = e.get("seq")
        if seq in by_seq:
            if by_seq[seq] != e:
                return {"status": "abstain", "reason": "conflicting_duplicate"}
            duplicate_count += 1
        else:
            by_seq[seq] = e
    ordered = sorted(by_seq.values(), key=lambda e: e["seq"])
    snap_by_seq = {s.get("snapshot_seq"): s for s in snapshots}
    quote = None
    recovered = False
    last_seq = None
    sessions = set()
    buy_qty = sell_qty = unknown_qty = 0
    buy_trades = sell_trades = unknown_trades = 0
    for e in ordered:
        seq = e["seq"]
        if last_seq is not None and seq != last_seq + 1:
            snap = snap_by_seq.get(seq - 1)
            if snap is None:
                return {"status": "abstain", "reason": "unrecovered_gap"}
            quote = (snap.get("bid_tick"), snap.get("ask_tick"), snap.get("bid_qty"), snap.get("ask_qty"))
            if not isinstance(quote[0], int) or not isinstance(quote[1], int) or quote[0] > quote[1] or not isinstance(quote[2], int) or not isinstance(quote[3], int) or quote[2] < 0 or quote[3] < 0:
                return {"status": "abstain", "reason": "invalid_transition"}
            recovered = True
            sessions.add(snap.get("session_id"))
        kind = e.get("kind")
        if kind == "quote":
            vals = (e.get("bid_tick"), e.get("ask_tick"), e.get("bid_qty"), e.get("ask_qty"))
            if not all(isinstance(x, int) for x in vals) or vals[0] > vals[1] or vals[2] < 0 or vals[3] < 0:
                return {"status": "abstain", "reason": "invalid_transition"}
            quote = vals
        elif kind == "trade":
            price = e.get("price_tick")
            qty = e.get("qty")
            if not isinstance(price, int) or not isinstance(qty, int) or qty <= 0:
                return {"status": "abstain", "reason": "invalid_transition"}
            if quote is not None and quote[0] < quote[1] and price == quote[1]:
                buy_qty += qty; buy_trades += 1
            elif quote is not None and quote[0] < quote[1] and price == quote[0]:
                sell_qty += qty; sell_trades += 1
            else:
                unknown_qty += qty; unknown_trades += 1
        else:
            return {"status": "abstain", "reason": "invalid_transition"}
        sessions.add(e.get("session_id"))
        last_seq = seq
    total = buy_qty + sell_qty + unknown_qty
    signed = buy_qty - sell_qty
    reason = "no_trades" if total == 0 else ("unknown_aggressor_direction" if unknown_qty else "complete_classification")
    label = "classified" if total > 0 and unknown_qty == 0 else "abstain"
    return {"status": "recovered" if recovered else "complete", "reason": reason,
            "duplicate_count": duplicate_count, "last_seq": last_seq,
            "sessions": sorted(sessions), "label": label,
            "buy_qty": buy_qty, "sell_qty": sell_qty, "unknown_qty": unknown_qty,
            "total_qty": total, "buy_trades": buy_trades, "sell_trades": sell_trades,
            "unknown_trades": unknown_trades, "signed_imbalance_qty": signed,
            "unknown_share_ppm": (unknown_qty * 1000000) // total if total else 0,
            "classification_bias_range_qty": [signed - unknown_qty, signed + unknown_qty]}
