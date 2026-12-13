from itertools import groupby


def _deduplicate(events):
    by_sequence = sorted(events, key=lambda event: event["seq"])
    unique = []
    duplicate_count = 0
    conflict = False
    for _, group in groupby(by_sequence, key=lambda event: event["seq"]):
        first = next(group)
        unique.append(first)
        variants = {tuple(sorted(first.items()))}
        for event in group:
            payload = tuple(sorted(event.items()))
            if payload in variants:
                duplicate_count += 1
            else:
                variants.add(payload)
        conflict |= len(variants) > 1
    return unique, duplicate_count, conflict


def _snapshot_book(snapshot):
    book = {}
    for level in snapshot["levels"]:
        key = (level["side"], level["price_tick"])
        qty = level["qty"]
        if qty < 0 or (key in book and book[key] != qty):
            return None
        book[key] = qty
    return book


def solve(events, snapshots, side, start_price_tick, decision_time_ns,
          min_sweep_levels, min_sweep_qty, min_cancel_qty):
    eligible = [
        event for event in events
        if event["recv_time_ns"] <= decision_time_ns
        and event["decision_time_ns"] <= decision_time_ns
    ]
    unique, duplicate_count, conflict = _deduplicate(eligible)
    sessions = {event["session_id"] for event in eligible}
    by_watermark = {}
    for snapshot in snapshots:
        by_watermark.setdefault(snapshot["snapshot_seq"], []).append(snapshot)

    status, label = "complete", "abstain"
    reason = None
    if not unique:
        reason = "no_data"
    elif conflict:
        reason = "conflicting_duplicate"

    last_seq = None
    book = {}
    consumed = set()
    target_trade_qty = cancel_qty = 0
    direction = "buy" if side == "A" else "sell"
    if reason is None:
        for event in unique:
            seq = event["seq"]
            if last_seq is not None and seq != last_seq + 1:
                matching = by_watermark.get(seq - 1, ())
                if not matching:
                    reason = "unrecovered_gap"
                    break
                snapshot = matching[0]
                replacement = _snapshot_book(snapshot)
                if replacement is None or any(
                    other["session_id"] != snapshot["session_id"]
                    or _snapshot_book(other) != replacement for other in matching[1:]
                ):
                    reason = "invalid_transition"
                    break
                book = replacement
                sessions.add(snapshot["session_id"])
                status = "recovered"

            key = (event["side"], event["price_tick"])
            qty = event["qty"]
            kind = event["kind"]
            if kind == "quote":
                book[key] = qty
            else:
                displayed = book.get(key, 0)
                if qty > displayed:
                    reason = "invalid_transition"
                    break
                remaining = displayed - qty
                book[key] = remaining
                if key[0] == side:
                    if kind == "cancel":
                        cancel_qty += qty
                    elif event["aggressor"] == direction:
                        target_trade_qty += qty
                        if remaining == 0:
                            consumed.add(key[1])
            last_seq = seq

    step = 1 if side == "A" else -1
    next_tick = start_price_tick
    sweep_levels = []
    while next_tick in consumed:
        sweep_levels.append(next_tick)
        next_tick += step

    if reason is not None:
        status = "abstain"
    else:
        sweep = len(sweep_levels) >= min_sweep_levels and target_trade_qty >= min_sweep_qty
        cancellation = cancel_qty >= min_cancel_qty
        if sweep and cancellation:
            reason = "mixed_sweep_and_cancellation"
        elif sweep:
            label, reason = "sweep", "consecutive_levels_consumed"
        elif cancellation and target_trade_qty == 0:
            label, reason = "cancellation", "explicit_cancellation"
        elif target_trade_qty > 0 and cancel_qty == 0:
            label, reason = "ordinary_execution", "single_level_execution"
        else:
            reason = "insufficient_evidence"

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
        "sweep_levels": sorted(sweep_levels),
        "remaining_qty_at_start": book.get((side, start_price_tick), 0),
    }
