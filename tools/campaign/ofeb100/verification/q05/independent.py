def _one_session(sessions, times):
    for session in sessions:
        if all(session.get("open_ns") <= t < session.get("close_ns") for t in times):
            return session.get("session")
    return None


def _abstain(reason):
    return {"label": "ABSTAIN", "reason": reason, "metrics": None}


def _payload(event):
    return {k: v for k, v in event.items() if k != "recv_time_ns"}


def _certified_events(case, session, start, end, decision, anchor_seq, seal_seq):
    if seal_seq < anchor_seq:
        return None
    needed = {}
    for event in case.get("events", []):
        if event.get("session") != session or event.get("recv_time_ns") > decision:
            continue
        if event.get("kind") in ("snapshot", "seal"):
            continue
        seq = event.get("seq")
        if not isinstance(seq, int) or seq < anchor_seq + 1 or seq > seal_seq:
            continue
        if not (start <= event.get("event_time_ns") <= end):
            return None
        old = needed.get(seq)
        body = _payload(event)
        if old is not None and _payload(old) != body:
            return None
        needed[seq] = event
    if len(needed) != seal_seq - anchor_seq:
        return None
    if any(seq not in needed for seq in range(anchor_seq + 1, seal_seq + 1)):
        return None
    ordered = [needed[seq] for seq in range(anchor_seq + 1, seal_seq + 1)]
    previous_time = None
    for event in ordered:
        current_time = event.get("event_time_ns")
        if previous_time is not None and current_time < previous_time:
            return None
        previous_time = current_time
    return ordered


def infer(case):
    start = case["window_start_ns"]
    end = case["window_end_ns"]
    decision = case["decision_time_ns"]
    session = _one_session(case.get("sessions", []), (start, end, decision))
    if session is None:
        return _abstain("session_boundary")

    eligible = [
        event for event in case.get("events", [])
        if event.get("session") == session and event.get("recv_time_ns") <= decision
    ]
    snapshots = [
        event for event in eligible
        if event.get("kind") == "snapshot" and event.get("event_time_ns") == start
    ]
    if not snapshots:
        return _abstain("missing_snapshot")
    seals = [
        event for event in eligible
        if event.get("kind") == "seal" and event.get("event_time_ns") == end
    ]
    if not seals:
        return _abstain("unsealed_window")
    snapshot = snapshots[0]
    seal = seals[0]
    anchor_seq = snapshot.get("through_seq")
    seal_seq = seal.get("through_seq")
    if not isinstance(anchor_seq, int) or not isinstance(seal_seq, int):
        return _abstain("sequence_gap")
    ordered = _certified_events(
        case, session, start, end, decision, anchor_seq, seal_seq
    )
    if ordered is None:
        return _abstain("sequence_gap")

    trades = {}
    corrections = []
    for event in ordered:
        if event.get("kind") == "trade":
            trades[event.get("trade_id")] = event
        elif event.get("kind") == "correct":
            corrections.append(event)
    final_qty = {trade_id: event.get("qty") for trade_id, event in trades.items()}
    trade_seq = {trade_id: event.get("seq") for trade_id, event in trades.items()}
    for correction in corrections:
        trade_id = correction.get("trade_id")
        if trade_id in final_qty and trade_seq[trade_id] < correction.get("seq"):
            final_qty[trade_id] = correction.get("qty")

    side = case["side"]
    direction = "buy" if side == "ask" else "sell"
    level = case["level_ticks"]
    for trade_id, event in trades.items():
        qty = final_qty[trade_id]
        if qty <= 0 or event.get("price_ticks") != level:
            continue
        if event.get("aggressor") == "unknown":
            return _abstain("unknown_aggressor")
        if event.get("aggressor") == direction and event.get("order_id") is None:
            return _abstain("missing_maker_id")

    orders = dict(snapshot.get("orders", {}))
    seen = set(orders)
    canceled = set()
    pending = None
    executed = 0
    same_cycles = 0
    same_refill = 0
    new_cycles = 0
    new_refill = 0
    max_lag = case["thresholds"]["max_refill_ns"]

    def consume(event, kind, order_id=None, qty=None):
        nonlocal pending, same_cycles, same_refill, new_cycles, new_refill
        if pending is None:
            return
        maker_id, depleted_qty, depleted_time, depth = pending
        lag = event.get("event_time_ns") - depleted_time
        if kind == "modify" and order_id == maker_id and lag <= max_lag:
            credit = min(depleted_qty, qty)
            same_cycles += 1
            same_refill += credit
        elif kind == "add" and depth == 0 and lag <= max_lag:
            credit = min(depleted_qty, qty)
            new_cycles += 1
            new_refill += credit
        pending = None

    for event in ordered:
        kind = event.get("kind")
        if kind in ("add", "modify", "cancel"):
            order_id = event.get("order_id")
            qty = event.get("qty")
            if kind == "add":
                if not isinstance(qty, int) or qty <= 0 or order_id in seen:
                    return _abstain("invalid_display_replay")
                consume(event, "add", order_id, qty)
                orders[order_id] = qty
                seen.add(order_id)
            elif kind == "modify":
                if (
                    not isinstance(qty, int) or qty <= 0 or order_id not in seen
                    or order_id in canceled or order_id not in orders
                ):
                    return _abstain("invalid_display_replay")
                consume(event, "modify", order_id, qty)
                orders[order_id] = qty
            else:
                if (
                    order_id not in seen or order_id in canceled
                    or order_id not in orders or orders[order_id] <= 0
                ):
                    return _abstain("invalid_display_replay")
                consume(event, "cancel", order_id, None)
                del orders[order_id]
                canceled.add(order_id)
            continue

        if kind != "trade":
            continue
        trade_id = event.get("trade_id")
        qty = final_qty.get(trade_id, 0)
        if qty <= 0 or event.get("price_ticks") != level:
            continue
        if event.get("aggressor") != direction:
            continue
        order_id = event.get("order_id")
        if order_id not in orders or orders[order_id] < qty:
            return _abstain("invalid_display_replay")
        consume(event, "hit", order_id, qty)
        orders[order_id] -= qty
        executed += qty
        if orders[order_id] == 0:
            pending = (order_id, qty, event.get("event_time_ns"), sum(orders.values()))

    metrics = {
        "executed_qty": executed,
        "same_id_cycles": same_cycles,
        "same_id_refill_qty": same_refill,
        "new_id_cycles": new_cycles,
        "new_id_refill_qty": new_refill,
        "iceberg_refill_qty_bounds": [0, same_refill + new_refill],
    }
    min_cycles = case["thresholds"]["min_cycles"]
    min_qty = case["thresholds"]["min_refill_qty"]
    same_ok = same_cycles >= min_cycles and same_refill >= min_qty
    new_ok = new_cycles >= min_cycles and new_refill >= min_qty
    if same_ok and new_ok:
        return {"label": "ABSTAIN", "reason": "competing_patterns", "metrics": metrics}
    if same_ok:
        return {
            "label": "NATIVE_COMPATIBLE",
            "reason": "same_id_replenishment",
            "metrics": metrics,
        }
    if new_ok:
        return {
            "label": "SYNTHETIC_COMPATIBLE",
            "reason": "new_id_replenishment",
            "metrics": metrics,
        }
    return {"label": "NO_PATTERN", "reason": "below_thresholds", "metrics": metrics}
