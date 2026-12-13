def _abstain(reason):
    return {"label": "ABSTAIN", "reason": reason, "metrics": None}


def _session_for(case):
    start = case["window_start_ns"]
    end = case["window_end_ns"]
    decision = case["decision_time_ns"]
    for session in case["sessions"]:
        if (
            session["open_ns"] <= start < session["close_ns"]
            and session["open_ns"] <= end < session["close_ns"]
            and session["open_ns"] <= decision < session["close_ns"]
        ):
            return session["session"]
    return None


def _metrics(aggressive, resting, replenished, adverse, retreat):
    return {
        "aggressive_qty": aggressive,
        "resting_qty_at_first_hit": resting,
        "replenished_qty": replenished,
        "adverse_ticks": adverse,
        "retreat_ticks": retreat,
    }


def classify(case):
    selected = _session_for(case)
    if selected is None:
        return _abstain("session_boundary")

    decision = case["decision_time_ns"]
    eligible = [
        event for event in case["events"]
        if event["session"] == selected and event["recv_time_ns"] <= decision
    ]
    start = case["window_start_ns"]
    end = case["window_end_ns"]
    anchors = [
        event for event in eligible
        if event["kind"] == "anchor" and event["event_time_ns"] == start
    ]
    if not anchors:
        return _abstain("missing_anchor")
    seals = [
        event for event in eligible
        if event["kind"] == "seal" and event["event_time_ns"] == end
    ]
    if not seals:
        return _abstain("unsealed_window")

    anchor = anchors[0]
    seal = seals[0]
    anchor_seq = anchor["through_seq"]
    seal_seq = seal["through_seq"]
    if seal_seq < anchor_seq:
        return _abstain("sequence_gap")

    required = range(anchor_seq + 1, seal_seq + 1)
    records = {}
    for event in eligible:
        if event["kind"] in ("anchor", "seal"):
            continue
        seq = event["seq"]
        if (
            anchor_seq < seq <= seal_seq
            and start <= event["event_time_ns"] <= end
            and seq not in records
        ):
            records[seq] = event
    for seq in required:
        if seq not in records:
            return _abstain("sequence_gap")

    ordered = [records[seq] for seq in required]
    corrections = {}
    for event in ordered:
        if event["kind"] == "correct":
            corrections[event["trade_id"]] = event["qty"]

    side = case["side"]
    level = case["level_ticks"]
    target_aggressor = "buy" if side == "ask" else "sell"
    corrected_trades = {}
    for event in ordered:
        if event["kind"] == "trade":
            qty = corrections.get(event["trade_id"], event["qty"])
            corrected_trades[event["seq"]] = (event, qty)
            if (
                qty > 0
                and event["price_ticks"] == level
                and event["aggressor"] == "unknown"
            ):
                return _abstain("unknown_aggressor")

    displayed = anchor["displayed_qty"]
    balance = 0
    aggressive = 0
    replenished = 0
    first_hit_resting = None
    hit_seq = None
    hit_found = False
    for event in ordered:
        kind = event["kind"]
        if kind == "trade":
            original, qty = corrected_trades[event["seq"]]
            if (
                qty > 0
                and original["price_ticks"] == level
                and original["aggressor"] == target_aggressor
            ):
                if not hit_found:
                    first_hit_resting = displayed
                    hit_seq = event["seq"]
                    hit_found = True
                displayed -= qty
                aggressive += qty
                balance += qty
        elif kind == "add":
            qty = event["qty"]
            if hit_found:
                matched = min(qty, balance)
                balance -= matched
                replenished += matched
            displayed += qty
        elif kind == "cancel":
            displayed -= event["qty"]
        if displayed < 0:
            return _abstain("depth_underflow")

    later_quotes = []
    if hit_found:
        for event in ordered:
            if event["kind"] == "quote" and event["seq"] > hit_seq:
                later_quotes.append(event["price_ticks"])
    if hit_found and not later_quotes:
        return _abstain("no_post_hit_quote")

    adverse = None
    retreat = None
    if hit_found:
        sign = 1 if side == "ask" else -1
        displacements = [sign * (price - level) for price in later_quotes]
        adverse = max([0] + displacements)
        retreat = -displacements[-1]

    metrics = _metrics(
        aggressive,
        first_hit_resting,
        replenished,
        adverse,
        retreat,
    )
    thresholds = case["thresholds"]
    if not hit_found:
        return {"label": "NO_ABSORPTION", "reason": "no_execution", "metrics": metrics}
    if aggressive < thresholds["min_aggressive_qty"]:
        reason = "low_aggressive_qty"
    elif first_hit_resting < thresholds["min_resting_qty"]:
        reason = "low_resting_qty"
    elif replenished < thresholds["min_replenished_qty"]:
        reason = "low_replenished_qty"
    elif adverse > thresholds["max_adverse_ticks"]:
        reason = "adverse_excursion"
    elif retreat < thresholds["min_retreat_ticks"]:
        reason = "insufficient_retreat"
    else:
        return {"label": "ABSORPTION", "reason": "thresholds_met", "metrics": metrics}
    return {"label": "NO_ABSORPTION", "reason": reason, "metrics": metrics}
