def _session(sessions, times):
    for item in sessions:
        if all(item.get("open_ns") <= t < item.get("close_ns") for t in times):
            return item.get("session")
    return None


def _abstain(reason):
    return {"label": "ABSTAIN", "reason": reason, "metrics": None}


def _body(event):
    return {key: value for key, value in event.items() if key != "recv_time_ns"}


def _range(case, session, start, end, decision, anchor_seq, seal_seq):
    if seal_seq < anchor_seq:
        return None
    by_seq = {}
    for event in case.get("events", []):
        if event.get("session") != session or event.get("recv_time_ns") > decision:
            continue
        if event.get("kind") in ("anchor", "seal"):
            continue
        seq = event.get("seq")
        if not isinstance(seq, int) or seq < anchor_seq + 1 or seq > seal_seq:
            continue
        if not (start <= event.get("event_time_ns") <= end):
            return None
        old = by_seq.get(seq)
        if old is not None and _body(old) != _body(event):
            return None
        by_seq[seq] = event
    if any(seq not in by_seq for seq in range(anchor_seq + 1, seal_seq + 1)):
        return None
    ordered = [by_seq[seq] for seq in range(anchor_seq + 1, seal_seq + 1)]
    last_time = None
    for event in ordered:
        event_time = event.get("event_time_ns")
        if last_time is not None and event_time < last_time:
            return None
        last_time = event_time
    return ordered


def divergence(case):
    start = case["window_start_ns"]
    split = case["split_ns"]
    end = case["window_end_ns"]
    decision = case["decision_time_ns"]
    session = _session(case.get("sessions", []), (start, split, end, decision))
    if session is None:
        return _abstain("session_boundary")

    eligible = [
        event for event in case.get("events", [])
        if event.get("session") == session and event.get("recv_time_ns") <= decision
    ]
    anchors = [
        event for event in eligible
        if event.get("kind") == "anchor" and event.get("event_time_ns") == start
    ]
    if not anchors:
        return _abstain("missing_anchor")
    seals = [
        event for event in eligible
        if event.get("kind") == "seal" and event.get("event_time_ns") == end
    ]
    if not seals:
        return _abstain("unsealed_window")
    anchor = anchors[0]
    seal = seals[0]
    anchor_seq = anchor.get("through_seq")
    seal_seq = seal.get("through_seq")
    if not isinstance(anchor_seq, int) or not isinstance(seal_seq, int):
        return _abstain("sequence_gap")
    ordered = _range(case, session, start, end, decision, anchor_seq, seal_seq)
    if ordered is None:
        return _abstain("sequence_gap")

    state = anchor.get("regime")
    prior_regime = state
    current_regime = None
    auction_by_time = {}
    for event in ordered:
        if event.get("kind") == "auction":
            auction_by_time.setdefault(event.get("event_time_ns"), []).append(event)
    unstable = False
    for event_time in sorted(auction_by_time):
        updates = auction_by_time[event_time]
        before = state
        if event_time > split and current_regime is None:
            current_regime = state
        for event in updates:
            state = event.get("regime")
        if event_time == start:
            prior_regime = state
        elif event_time == split:
            current_regime = state
        elif start < event_time < split or split < event_time <= end:
            if state != before:
                unstable = True
    if current_regime is None:
        current_regime = state
    if prior_regime == "transition" or current_regime == "transition":
        unstable = True
    if unstable:
        return _abstain("unstable_auction")

    marks = {}
    for event in ordered:
        if event.get("kind") == "mark" and event.get("event_time_ns") in (split, end):
            timestamp = event.get("event_time_ns")
            old = marks.get(timestamp)
            if old is None or event.get("seq") > old.get("seq"):
                marks[timestamp] = event
    if split not in marks or end not in marks:
        return _abstain("missing_boundary_mark")

    trades = {}
    corrections = []
    for event in ordered:
        if event.get("kind") == "trade":
            trades[event.get("trade_id")] = event
        elif event.get("kind") == "correct":
            corrections.append(event)
    quantities = {trade_id: event.get("qty") for trade_id, event in trades.items()}
    trade_seq = {trade_id: event.get("seq") for trade_id, event in trades.items()}
    for event in corrections:
        trade_id = event.get("trade_id")
        if trade_id in quantities and trade_seq[trade_id] < event.get("seq"):
            quantities[trade_id] = event.get("qty")

    prior_buy = prior_sell = prior_unknown = 0
    current_buy = current_sell = current_unknown = 0
    for trade_id, event in trades.items():
        qty = quantities[trade_id]
        if qty <= 0:
            continue
        if event.get("event_time_ns") < split:
            if event.get("aggressor") == "buy":
                prior_buy += qty
            elif event.get("aggressor") == "sell":
                prior_sell += qty
            else:
                prior_unknown += qty
        else:
            if event.get("aggressor") == "buy":
                current_buy += qty
            elif event.get("aggressor") == "sell":
                current_sell += qty
            else:
                current_unknown += qty

    prior_volume = prior_buy + prior_sell + prior_unknown
    current_volume = current_buy + current_sell + current_unknown
    thresholds = case["thresholds"][current_regime]
    if prior_volume < thresholds["min_volume"] or current_volume < thresholds["min_volume"]:
        return _abstain("insufficient_volume")

    prior_low = prior_buy - prior_sell - prior_unknown
    prior_high = prior_buy - prior_sell + prior_unknown
    current_low = current_buy - current_sell - current_unknown
    current_high = current_buy - current_sell + current_unknown
    shift_low = current_low * prior_volume - prior_high * current_volume
    shift_high = current_high * prior_volume - prior_low * current_volume
    shift_den = prior_volume * current_volume
    price_change = marks[end].get("price_ticks") - marks[split].get("price_ticks")
    metrics = {
        "prior_regime": prior_regime,
        "current_regime": current_regime,
        "prior_volume": prior_volume,
        "current_volume": current_volume,
        "prior_delta_bounds": [prior_low, prior_high],
        "current_delta_bounds": [current_low, current_high],
        "price_change_ticks": price_change,
        "shift_low_num": shift_low,
        "shift_high_num": shift_high,
        "shift_den": shift_den,
    }
    if abs(price_change) < thresholds["min_price_ticks"]:
        return {"label": "NO_DIVERGENCE", "reason": "price_below_threshold", "metrics": metrics}

    threshold = thresholds["min_delta_shift_bps"] * shift_den
    if price_change > 0:
        low_pass = 10000 * shift_low <= -threshold
        high_pass = 10000 * shift_high <= -threshold
        if low_pass and high_pass:
            return {
                "label": "BEARISH_DIVERGENCE",
                "reason": "robust_opposition",
                "metrics": metrics,
            }
        if low_pass != high_pass:
            return {
                "label": "ABSTAIN",
                "reason": "unknown_direction_straddles_gate",
                "metrics": metrics,
            }
    else:
        low_pass = 10000 * shift_low >= threshold
        high_pass = 10000 * shift_high >= threshold
        if low_pass and high_pass:
            return {
                "label": "BULLISH_DIVERGENCE",
                "reason": "robust_opposition",
                "metrics": metrics,
            }
        if low_pass != high_pass:
            return {
                "label": "ABSTAIN",
                "reason": "unknown_direction_straddles_gate",
                "metrics": metrics,
            }
    return {"label": "NO_DIVERGENCE", "reason": "delta_below_threshold", "metrics": metrics}
