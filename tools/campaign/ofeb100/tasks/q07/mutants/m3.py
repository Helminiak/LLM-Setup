# violates: unknown_bounds
# Carry unknown volume in the denominator but treat its sign as neutral.
"""Exact interval calculation for the synthetic auction comparison."""


def _result(label, reason, metrics=None):
    return {"label": label, "reason": reason, "metrics": metrics}


def _window(case, session):
    start = case["window_start_ns"]
    end = case["window_end_ns"]
    decision = case["decision_time_ns"]
    anchor = seal = None
    by_sequence = {}
    for event in case["events"]:
        if event["session"] != session or event["recv_time_ns"] > decision:
            continue
        if event["kind"] == "anchor":
            if event["event_time_ns"] == start:
                anchor = event
        elif event["kind"] == "seal":
            if event["event_time_ns"] == end:
                seal = event
        else:
            by_sequence[event["seq"]] = event

    if anchor is None:
        return None, None, "missing_anchor"
    if seal is None:
        return None, None, "unsealed_window"
    lower = anchor["through_seq"]
    upper = seal["through_seq"]
    tape = [
        by_sequence[seq] for seq in sorted(by_sequence)
        if lower < seq <= upper
        and start <= by_sequence[seq]["event_time_ns"] <= end
    ]
    if upper < lower or len(tape) != upper - lower:
        return None, None, "sequence_gap"
    return anchor["regime"], tape, None


def _regimes(tape, opening, start, split):
    updates = {
        event["event_time_ns"]: event["regime"]
        for event in tape if event["kind"] == "auction"
    }
    prior = state = updates.pop(start, opening)
    current = updates.pop(split, prior)
    if "transition" in (prior, current):
        return None
    for time in sorted(updates):
        if time > split:
            state = current
        if updates[time] != state:
            return None
    return prior, current


def _volumes(tape, split):
    revisions = {
        event["trade_id"]: event["qty"]
        for event in tape if event["kind"] == "correct"
    }
    prior = dict(buy=0, sell=0, unknown=0)
    current = dict(prior)
    for event in tape:
        if event["kind"] == "trade":
            bucket = prior if event["event_time_ns"] < split else current
            bucket[event["aggressor"]] += revisions.get(event["trade_id"], event["qty"])
    return prior, current


def _bounds(bucket):
    signed = bucket["buy"] - bucket["sell"]
    unknown = bucket["unknown"]
    return signed, signed


def divergence(case):
    start = case["window_start_ns"]
    split = case["split_ns"]
    end = case["window_end_ns"]
    session = next(
        (item["session"] for item in case["sessions"]
         if item["open_ns"] <= start and case["decision_time_ns"] < item["close_ns"]),
        None,
    )
    if session is None:
        return _result("ABSTAIN", "session_boundary")
    opening, tape, reason = _window(case, session)
    if reason:
        return _result("ABSTAIN", reason)

    regimes = _regimes(tape, opening, start, split)
    if regimes is None:
        return _result("ABSTAIN", "unstable_auction")
    prior_regime, current_regime = regimes
    marks = {
        event["event_time_ns"]: event["price_ticks"]
        for event in tape if event["kind"] == "mark"
    }
    if split not in marks or end not in marks:
        return _result("ABSTAIN", "missing_boundary_mark")

    limits = case["thresholds"][current_regime]
    prior, current = _volumes(tape, split)
    prior_volume = sum(prior.values())
    current_volume = sum(current.values())
    if min(prior_volume, current_volume) < limits["min_volume"]:
        return _result("ABSTAIN", "insufficient_volume")

    prior_low, prior_high = _bounds(prior)
    current_low, current_high = _bounds(current)
    low = current_low * prior_volume - prior_high * current_volume
    high = current_high * prior_volume - prior_low * current_volume
    denominator = prior_volume * current_volume
    move = marks[end] - marks[split]
    metrics = {
        "prior_regime": prior_regime,
        "current_regime": current_regime,
        "prior_volume": prior_volume,
        "current_volume": current_volume,
        "prior_delta_bounds": [prior_low, prior_high],
        "current_delta_bounds": [current_low, current_high],
        "price_change_ticks": move,
        "shift_low_num": low,
        "shift_high_num": high,
        "shift_den": denominator,
    }
    if abs(move) < limits["min_price_ticks"]:
        return _result("NO_DIVERGENCE", "price_below_threshold", metrics)

    gate = limits["min_delta_shift_bps"] * denominator
    if move > 0:
        label = "BEARISH_DIVERGENCE"
        worst, best = -high, -low
    else:
        label = "BULLISH_DIVERGENCE"
        worst, best = low, high

    if 10000 * worst >= gate:
        return _result(label, "robust_opposition", metrics)
    if 10000 * best >= gate:
        return _result("ABSTAIN", "unknown_direction_straddles_gate", metrics)
    return _result("NO_DIVERGENCE", "delta_below_threshold", metrics)
