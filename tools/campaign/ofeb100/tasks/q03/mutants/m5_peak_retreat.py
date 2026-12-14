def abstain(reason):
    return {"label": "ABSTAIN", "reason": reason, "metrics": None}


def certify(case):
    start, end, cutoff = (
        case["window_start_ns"], case["window_end_ns"], case["decision_time_ns"]
    )
    session = next((window["session"] for window in case["sessions"]
                    if window["open_ns"] <= start and cutoff < window["close_ns"]), None)
    if session is None:
        return "session_boundary", None, ()

    anchor = seal = None
    records = {}
    for event in case["events"]:
        if event["session"] != session or event["recv_time_ns"] > cutoff:
            continue
        kind = event["kind"]
        if kind == "anchor":
            if event["event_time_ns"] == start:
                anchor = event
        elif kind == "seal":
            if event["event_time_ns"] == end:
                seal = event
        else:
            records[event["seq"]] = event

    if anchor is None:
        return "missing_anchor", None, ()
    if seal is None:
        return "unsealed_window", None, ()
    low, high = anchor["through_seq"], seal["through_seq"]
    tape = [records[seq] for seq in sorted(records) if low < seq <= high]
    if high < low or len(tape) != high - low:
        return "sequence_gap", None, ()
    if any(not start <= event["event_time_ns"] <= end for event in tape):
        return "sequence_gap", None, ()
    return None, anchor["displayed_qty"], tape


def classify(case):
    problem, depth, tape = certify(case)
    if problem:
        return abstain(problem)

    level = case["level_ticks"]
    direction = "buy" if case["side"] == "ask" else "sell"
    sign = 1 if direction == "buy" else -1
    corrected = {event["trade_id"]: event["qty"] for event in tape
                 if event["kind"] == "correct"}
    executions = {}
    for event in tape:
        if event["kind"] != "trade" or event["price_ticks"] != level:
            continue
        qty = corrected.get(event["trade_id"], event["qty"])
        if not qty:
            continue
        aggressor = event["aggressor"]
        if aggressor == "unknown":
            return abstain("unknown_aggressor")
        if aggressor == direction:
            executions[event["seq"]] = qty

    first_depth = last_displacement = best_displacement = None
    aggressive = unmatched = replenished = adverse = 0
    for event in tape:
        kind = event["kind"]
        qty = executions.get(event["seq"], 0)
        if qty:
            if first_depth is None:
                first_depth = depth
            aggressive += qty
            unmatched += qty
            depth -= qty
        elif kind == "add":
            depth += event["qty"]
            matched = min(event["qty"], unmatched)
            unmatched -= matched
            replenished += matched
        elif kind == "cancel":
            depth -= event["qty"]
        elif kind == "quote" and first_depth is not None:
            last_displacement = sign * (event["price_ticks"] - level)
            adverse = max(adverse, last_displacement)
            if best_displacement is None or last_displacement < best_displacement:
                best_displacement = last_displacement
        if depth < 0:
            return abstain("depth_underflow")

    if first_depth is not None and last_displacement is None:
        return abstain("no_post_hit_quote")
    retreat = None if best_displacement is None else -best_displacement
    metrics = {
        "aggressive_qty": aggressive,
        "resting_qty_at_first_hit": first_depth,
        "replenished_qty": replenished,
        "adverse_ticks": adverse if first_depth is not None else None,
        "retreat_ticks": retreat,
    }
    bounds = case["thresholds"]
    if not aggressive:
        reason = "no_execution"
    elif aggressive < bounds["min_aggressive_qty"]:
        reason = "low_aggressive_qty"
    elif first_depth < bounds["min_resting_qty"]:
        reason = "low_resting_qty"
    elif replenished < bounds["min_replenished_qty"]:
        reason = "low_replenished_qty"
    elif adverse > bounds["max_adverse_ticks"]:
        reason = "adverse_excursion"
    elif retreat < bounds["min_retreat_ticks"]:
        reason = "insufficient_retreat"
    else:
        return {"label": "ABSORPTION", "reason": "thresholds_met", "metrics": metrics}
    return {"label": "NO_ABSORPTION", "reason": reason, "metrics": metrics}
