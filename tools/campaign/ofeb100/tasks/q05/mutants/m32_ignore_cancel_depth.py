# violates: display_replay, replenishment_accounting
# Cancel removes the order but does not reduce visible depth.
"""Exact replay for the synthetic iceberg evidence contract."""


def _result(label, reason, metrics=None):
    return {"label": label, "reason": reason, "metrics": metrics}


def _window(case, session):
    start = case["window_start_ns"]
    end = case["window_end_ns"]
    decision = case["decision_time_ns"]
    snapshot = seal = None
    by_sequence = {}
    for event in case["events"]:
        if event["session"] != session or event["recv_time_ns"] > decision:
            continue
        if event["kind"] == "snapshot":
            if event["event_time_ns"] == start:
                snapshot = event
        elif event["kind"] == "seal":
            if event["event_time_ns"] == end:
                seal = event
        else:
            by_sequence[event["seq"]] = event

    if snapshot is None:
        return None, None, "missing_snapshot"
    if seal is None:
        return None, None, "unsealed_window"

    lower = snapshot["through_seq"]
    upper = seal["through_seq"]
    tape = [
        by_sequence[seq] for seq in sorted(by_sequence)
        if lower < seq <= upper
        and start <= by_sequence[seq]["event_time_ns"] <= end
    ]
    if upper < lower or len(tape) != upper - lower:
        return None, None, "sequence_gap"
    return snapshot["orders"], tape, None


def _target_hits(tape, price, direction):
    corrected = {
        event["trade_id"]: event["qty"]
        for event in tape if event["kind"] == "correct"
    }
    hits = {}
    unattributed = False
    for event in tape:
        if event["kind"] != "trade" or event["price_ticks"] != price:
            continue
        quantity = corrected.get(event["trade_id"], event["qty"])
        if not quantity:
            continue
        if event["aggressor"] == "unknown":
            return None, "unknown_aggressor"
        if event["aggressor"] == direction:
            hits[event["seq"]] = quantity
            unattributed |= event["order_id"] is None
    return hits, "missing_maker_id" if unattributed else None


def _measure(orders, tape, hits, max_lag):
    display = dict(orders)
    seen = set(display)
    depth = sum(display.values())
    metrics = dict(
        executed_qty=0, same_id_cycles=0, same_id_refill_qty=0,
        new_id_cycles=0, new_id_refill_qty=0,
    )
    opportunity = None
    for event in tape:
        kind = event["kind"]
        if kind == "correct" or (kind == "trade" and event["seq"] not in hits):
            continue
        order_id = event["order_id"]
        time = event["event_time_ns"]
        previous = display.get(order_id, 0)
        if kind == "add":
            if order_id in seen:
                return None
            seen.add(order_id)
            updated = event["qty"]
        elif kind == "modify":
            if order_id not in display:
                return None
            updated = event["qty"]
        elif kind == "cancel":
            if not previous:
                return None
            updated = 0
        else:
            quantity = hits[event["seq"]]
            if quantity > previous:
                return None
            updated = previous - quantity
            metrics["executed_qty"] += quantity

        if opportunity is not None:
            maker, hit_time, hit_qty, level_empty = opportunity
            if time - hit_time <= max_lag:
                if kind == "modify" and order_id == maker:
                    metrics["same_id_cycles"] += 1
                    metrics["same_id_refill_qty"] += min(hit_qty, updated)
                elif kind == "add" and level_empty:
                    metrics["new_id_cycles"] += 1
                    metrics["new_id_refill_qty"] += min(hit_qty, updated)

        if kind != "cancel":
            depth += updated - previous
        if kind == "cancel":
            del display[order_id]
        else:
            display[order_id] = updated
        opportunity = None
        if kind == "trade" and not updated:
            opportunity = (order_id, time, quantity, depth == 0)

    total_credit = metrics["same_id_refill_qty"] + metrics["new_id_refill_qty"]
    metrics["iceberg_refill_qty_bounds"] = [0, total_credit]
    return metrics


def infer(case):
    session = next(
        (item["session"] for item in case["sessions"]
         if item["open_ns"] <= case["window_start_ns"]
         and case["decision_time_ns"] < item["close_ns"]),
        None,
    )
    if session is None:
        return _result("ABSTAIN", "session_boundary")
    orders, tape, reason = _window(case, session)
    if reason:
        return _result("ABSTAIN", reason)

    direction = "buy" if case["side"] == "ask" else "sell"
    hits, reason = _target_hits(tape, case["level_ticks"], direction)
    if reason:
        return _result("ABSTAIN", reason)

    limits = case["thresholds"]
    metrics = _measure(orders, tape, hits, limits["max_refill_ns"])
    if metrics is None:
        return _result("ABSTAIN", "invalid_display_replay")
    same, new = (
        metrics[family + "_cycles"] >= limits["min_cycles"]
        and metrics[family + "_refill_qty"] >= limits["min_refill_qty"]
        for family in ("same_id", "new_id")
    )
    if same and new:
        return _result("ABSTAIN", "competing_patterns", metrics)
    if same:
        return _result("NATIVE_COMPATIBLE", "same_id_replenishment", metrics)
    if new:
        return _result("SYNTHETIC_COMPATIBLE", "new_id_replenishment", metrics)
    return _result("NO_PATTERN", "below_thresholds", metrics)
