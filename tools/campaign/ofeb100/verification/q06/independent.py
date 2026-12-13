"""Independent replay of the synthetic liquidity-event protocol."""


def _snapshot_state(candidates):
    """Return the replacement book and session if the snapshots agree."""
    state = None
    for snapshot in candidates:
        levels = {}
        for level in snapshot["levels"]:
            key = (level["side"], level["price_tick"])
            qty = level["qty"]
            if type(qty) is not int or qty < 0:
                return None
            if key in levels and levels[key] != qty:
                return None
            levels[key] = qty

        book = {key: qty for key, qty in levels.items() if qty > 0}
        candidate = (book, snapshot["session_id"])
        if state is not None and candidate != state:
            return None
        state = candidate
    return state


def solve(events, snapshots, side, start_price_tick, decision_time_ns,
          min_sweep_levels, min_sweep_qty, min_cancel_qty):
    by_seq = {}
    duplicate_count = 0
    for event in events:
        if (event["recv_time_ns"] > decision_time_ns
                or event["decision_time_ns"] > decision_time_ns):
            continue
        variants = by_seq.setdefault(event["seq"], [])
        if event in variants:
            duplicate_count += 1
        else:
            variants.append(event)

    step = 1 if side == "A" else -1
    aggressor = "buy" if side == "A" else "sell"
    book = {}
    sessions = set()
    consumed = set()
    target_trade_qty = cancel_qty = 0
    last_seq = None
    replay_status = "complete"

    def sweep_levels():
        levels = []
        price = start_price_tick
        while price in consumed:
            levels.append(price)
            price += step
        return sorted(levels)

    def result(reason, *, status="abstain", label="abstain"):
        return {
            "status": status,
            "reason": reason,
            "duplicate_count": duplicate_count,
            "last_seq": last_seq,
            "sessions": sorted(sessions),
            "label": label,
            "target_trade_qty": target_trade_qty,
            "cancel_qty": cancel_qty,
            "levels_consumed": len(consumed),
            "sweep_levels": sweep_levels(),
            "remaining_qty_at_start": book.get((side, start_price_tick), 0),
        }

    if not by_seq:
        return result("no_data")
    if any(len(variants) > 1 for variants in by_seq.values()):
        return result("conflicting_duplicate")

    snapshots_by_seq = {}
    for snapshot in snapshots:
        snapshots_by_seq.setdefault(snapshot["snapshot_seq"], []).append(snapshot)

    for seq in sorted(by_seq):
        if last_seq is not None and seq != last_seq + 1:
            candidates = snapshots_by_seq.get(seq - 1)
            if not candidates:
                return result("unrecovered_gap")
            state = _snapshot_state(candidates)
            if state is None:
                return result("invalid_transition")
            book, snapshot_session = state
            sessions.add(snapshot_session)
            last_seq = seq - 1
            replay_status = "recovered"

        event = by_seq[seq][0]
        kind, qty = event["kind"], event["qty"]
        key = (event["side"], event["price_tick"])
        if kind == "quote":
            remaining = qty
        else:
            displayed = book.get(key, 0)
            if qty > displayed:
                return result("invalid_transition")
            remaining = displayed - qty
            if event["side"] == side:
                if kind == "cancel":
                    cancel_qty += qty
                elif event["aggressor"] == aggressor:
                    target_trade_qty += qty
                    if remaining == 0:
                        consumed.add(event["price_tick"])

        if remaining:
            book[key] = remaining
        else:
            book.pop(key, None)
        last_seq = seq
        sessions.add(event["session_id"])

    levels = sweep_levels()
    has_sweep = (bool(levels) and len(levels) >= min_sweep_levels
                 and target_trade_qty >= min_sweep_qty)
    if has_sweep:
        if cancel_qty >= min_cancel_qty:
            return result("mixed_sweep_and_cancellation")
        return result("consecutive_levels_consumed", status=replay_status, label="sweep")
    if cancel_qty >= min_cancel_qty and target_trade_qty == 0:
        return result("explicit_cancellation", status=replay_status, label="cancellation")
    if target_trade_qty > 0 and cancel_qty == 0:
        return result("single_level_execution", status=replay_status, label="ordinary_execution")
    return result("insufficient_evidence")
