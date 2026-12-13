def solve(events, snapshots, side, start_price_tick, decision_time_ns, min_sweep_levels, min_sweep_qty, min_cancel_qty):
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
    if not by_seq:
        return {"status": "abstain", "reason": "no_data"}
    ordered = sorted(by_seq.values(), key=lambda e: e["seq"])
    snap_by_seq = {s.get("snapshot_seq"): s for s in snapshots}
    book = {}
    recovered = False
    last_seq = None
    sessions = set()
    target_trade_qty = 0
    cancel_qty = 0
    consumed = set()
    consumed_times = {}
    for e in ordered:
        seq = e["seq"]
        if last_seq is not None and seq != last_seq + 1:
            snap = snap_by_seq.get(seq - 1)
            if snap is None:
                return {"status": "abstain", "reason": "unrecovered_gap"}
            book = {}
            for level in snap.get("levels", []):
                key = (level.get("side"), level.get("price_tick"))
                qty = level.get("qty")
                if key[0] not in ("A", "B") or not isinstance(key[1], int) or not isinstance(qty, int) or qty < 0:
                    return {"status": "abstain", "reason": "invalid_transition"}
                book[key] = qty
            recovered = True
            sessions.add(snap.get("session_id"))
        kind = e.get("kind")
        eside = e.get("side")
        price = e.get("price_tick")
        qty = e.get("qty")
        if eside not in ("A", "B") or not isinstance(price, int) or not isinstance(qty, int):
            return {"status": "abstain", "reason": "invalid_transition"}
        if kind == "quote":
            if qty < 0:
                return {"status": "abstain", "reason": "invalid_transition"}
            book[(eside, price)] = qty
        elif kind in ("trade", "cancel"):
            if qty <= 0 or qty > book.get((eside, price), 0):
                return {"status": "abstain", "reason": "invalid_transition"}
            book[(eside, price)] -= qty
            if kind == "cancel":
                if eside == side:
                    cancel_qty += qty
            else:
                wanted = "buy" if side == "A" else "sell"
                if eside == side and e.get("aggressor") == wanted:
                    target_trade_qty += qty
                    if book[(eside, price)] == 0:
                        consumed.add(price)
                        consumed_times.setdefault(price, []).append(e.get("event_time_ns"))
        else:
            return {"status": "abstain", "reason": "invalid_transition"}
        sessions.add(e.get("session_id"))
        last_seq = seq
    direction = 1 if side == "A" else -1
    sweep_levels = []
    for n in range(max(0, min_sweep_levels)):
        price = start_price_tick + direction * n
        if price in consumed:
            sweep_levels.append(price)
        else:
            break
    sweep_times = [t for price in sweep_levels for t in consumed_times.get(price, [])]
    within_sweep_window = bool(sweep_times) and max(sweep_times) - min(sweep_times) <= 3 * 10**9
    is_sweep = (len(sweep_levels) >= min_sweep_levels and target_trade_qty >= min_sweep_qty
                and within_sweep_window)
    if is_sweep and cancel_qty >= min_cancel_qty:
        label, reason = "abstain", "mixed_sweep_and_cancellation"
    elif is_sweep:
        label, reason = "sweep", "consecutive_levels_consumed"
    elif cancel_qty >= min_cancel_qty and target_trade_qty == 0:
        label, reason = "cancellation", "explicit_cancellation"
    elif target_trade_qty > 0 and cancel_qty == 0:
        label, reason = "ordinary_execution", "single_level_execution"
    else:
        label, reason = "abstain", "insufficient_evidence"
    remaining = book.get((side, start_price_tick), 0)
    return {"status": "recovered" if recovered else "complete", "reason": reason,
            "duplicate_count": duplicate_count, "last_seq": last_seq,
            "sessions": sorted(sessions), "label": label,
            "target_trade_qty": target_trade_qty, "cancel_qty": cancel_qty,
            "levels_consumed": len(consumed), "sweep_levels": sorted(sweep_levels),
            "remaining_qty_at_start": remaining}
