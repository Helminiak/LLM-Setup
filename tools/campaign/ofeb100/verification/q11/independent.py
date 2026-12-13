_MINUTE = 60000000000


def _session_by_id(sessions, session_id):
    for session in sessions:
        if session.get("session_id") == session_id:
            return session
    return None


def _slots(session, minute_of_day):
    found = []
    current = session.get("open_ns")
    close = session.get("close_ns")
    while current + _MINUTE <= close:
        offset = None
        for segment in session.get("offsets", []):
            if segment.get("start_ns") <= current < segment.get("end_ns"):
                offset = segment.get("utc_offset_min")
                break
        if offset is not None:
            local_minute = (current // _MINUTE + offset) % 1440
            if local_minute == minute_of_day:
                found.append(current)
        current += _MINUTE
    return found


def _body(event):
    return {key: value for key, value in event.items() if key != "recv_time_ns"}


def _slot_quantity(case, session_id, slot_start, decision):
    records = {}
    for event in case.get("events", []):
        if (
            event.get("session_id") != session_id
            or event.get("slot_start_ns") != slot_start
            or event.get("recv_time_ns") > decision
        ):
            continue
        kind = event.get("kind")
        seq = event.get("seq")
        key = (kind, seq)
        old = records.get(key)
        if old is not None and _body(old) != _body(event):
            return None
        records[key] = event

    seal_records = [
        event for (kind, _), event in records.items() if kind == "seal"
    ]
    if not seal_records:
        return None
    published = max(event.get("seq") for event in seal_records)
    snapshots = [
        event for (kind, seq), event in records.items()
        if kind == "snapshot" and seq <= published
    ]
    if not snapshots:
        return None
    snapshot = max(snapshots, key=lambda event: event.get("seq"))
    quantity = snapshot.get("qty")
    if not isinstance(quantity, int) or quantity < 0:
        return None
    snapshot_seq = snapshot.get("seq")
    adjustments = {
        seq: event for (kind, seq), event in records.items()
        if kind == "adjust" and snapshot_seq < seq <= published
    }
    for seq in range(snapshot_seq + 1, published + 1):
        if seq not in adjustments:
            return None
        quantity += adjustments[seq].get("qty_delta")
        if quantity < 0:
            return None
    return quantity


def _baseline(case, selected, minute_of_day, decision):
    quantities = []
    matched = 0
    for session in selected:
        matching = _slots(session, minute_of_day)
        if len(matching) != 1:
            continue
        matched += 1
        quantity = _slot_quantity(
            case, session.get("session_id"), matching[0], decision
        )
        if quantity is not None:
            quantities.append(quantity)
    count = len(quantities)
    total = sum(quantities)
    squares = sum(quantity * quantity for quantity in quantities)
    dispersion = count * squares - total * total
    mean = [total, count] if count > 0 else None
    variance = [dispersion, count * (count - 1)] if count >= 2 else None
    return {
        "prior_sessions": len(selected),
        "matched_slots": matched,
        "observed": count,
        "mean": mean,
        "sample_variance": variance,
    }


def minute_baseline(case):
    sessions = case.get("sessions", [])
    target = _session_by_id(sessions, case["target_session_id"])
    minute_of_day = case["minute_of_day"]
    decision = case["decision_time_ns"]
    if target is None:
        return {
            "status": "NO_TARGET_SLOT",
            "current_qty": None,
            "baseline": None,
        }
    target_slots = _slots(target, minute_of_day)
    if len(target_slots) != 1:
        return {
            "status": "NO_TARGET_SLOT",
            "current_qty": None,
            "baseline": None,
        }
    target_slot = target_slots[0]
    if target_slot + _MINUTE > decision or decision > target.get("close_ns"):
        return {
            "status": "DECISION_OUTSIDE_SLOT",
            "current_qty": None,
            "baseline": None,
        }

    prior = [
        session for session in sessions
        if session.get("open_ns") < target.get("open_ns")
    ]
    prior.sort(key=lambda session: session.get("open_ns"), reverse=True)
    selected = prior[:20]
    baseline = _baseline(case, selected, minute_of_day, decision)
    current = _slot_quantity(
        case, target.get("session_id"), target_slot, decision
    )
    if current is None:
        return {
            "status": "MISSING_CURRENT",
            "current_qty": None,
            "baseline": baseline,
        }
    if baseline["observed"] < case["min_observations"]:
        return {
            "status": "INSUFFICIENT_HISTORY",
            "current_qty": current,
            "baseline": baseline,
        }

    count = baseline["observed"]
    total = baseline["mean"][0]
    dispersion = baseline["sample_variance"][0]
    deviation = count * current - total
    abnormal = deviation != 0 and (
        dispersion == 0
        or (count - 1) * deviation * deviation >= 9 * count * dispersion
    )
    if abnormal and deviation > 0:
        status = "HIGH"
    elif abnormal and deviation < 0:
        status = "LOW"
    else:
        status = "NORMAL"
    return {"status": status, "current_qty": current, "baseline": baseline}
