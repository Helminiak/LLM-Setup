"""Defect: seek twenty observations by walking past gaps beyond the scheduled lookback"""

MINUTE_NS = 60_000_000_000
DAY_MINUTES = 1440


def unique_slot(session, minute):
    match = None
    for segment in session["offsets"]:
        start = segment["start_ns"] // MINUTE_NS
        stop = segment["end_ns"] // MINUTE_NS
        phase = (minute - start - segment["utc_offset_min"]) % DAY_MINUTES
        first = start + phase
        if first >= stop:
            continue
        if match is not None or first + DAY_MINUTES < stop:
            return None
        match = first * MINUTE_NS
    return match


def certified_qty(events):
    seals = [event["seq"] for event in events if event["kind"] == "seal"]
    if not seals:
        return None
    head = max(seals)
    snapshots = {
        event["seq"]: event["qty"] for event in events
        if event["kind"] == "snapshot" and event["seq"] <= head
    }
    if not snapshots:
        return None

    anchor = max(snapshots)
    deltas = {
        event["seq"]: event["qty_delta"] for event in events
        if event["kind"] == "adjust" and anchor < event["seq"] <= head
    }
    if len(deltas) != head - anchor:
        return None
    return snapshots[anchor] + sum(deltas.values())


def minute_baseline(case):
    sessions = sorted(case["sessions"], key=lambda session: session["open_ns"])
    target_index = next(
        index for index, session in enumerate(sessions)
        if session["session_id"] == case["target_session_id"]
    )
    target = sessions[target_index]
    minute = case["minute_of_day"]
    decision = case["decision_time_ns"]
    slot = unique_slot(target, minute)
    if slot is None:
        return {"status": "NO_TARGET_SLOT", "current_qty": None, "baseline": None}
    if not slot + MINUTE_NS <= decision <= target["close_ns"]:
        return {"status": "DECISION_OUTSIDE_SLOT", "current_qty": None, "baseline": None}

    by_slot = {}
    for event in case["events"]:
        if event["recv_time_ns"] <= decision:
            key = (event["session_id"], event["slot_start_ns"])
            by_slot.setdefault(key, []).append(event)

    current = certified_qty(by_slot.get((target["session_id"], slot), []))
    quantities = []
    matched = 0
    walked = 0
    for session in reversed(sessions[:target_index]):
        walked += 1
        historical_slot = unique_slot(session, minute)
        if historical_slot is not None:
            matched += 1
            quantity = certified_qty(by_slot.get((session["session_id"], historical_slot), []))
            if quantity is not None:
                quantities.append(quantity)
                if len(quantities) == 20:
                    break
    history = sessions[target_index - walked:target_index]

    n = len(quantities)
    total = sum(quantities)
    variance_num = n * sum(qty * qty for qty in quantities) - total * total
    baseline = {
        "prior_sessions": len(history),
        "matched_slots": matched,
        "observed": n,
        "mean": [total, n] if n else None,
        "sample_variance": [variance_num, n * (n - 1)] if n >= 2 else None,
    }

    if current is None:
        status = "MISSING_CURRENT"
    elif n < case["min_observations"]:
        status = "INSUFFICIENT_HISTORY"
    else:
        difference = n * current - total
        abnormal = difference != 0 and (n - 1) * difference**2 >= 9 * n * variance_num
        status = ("HIGH" if difference > 0 else "LOW") if abnormal else "NORMAL"

    return {"status": status, "current_qty": current, "baseline": baseline}
