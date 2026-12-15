# violates: validation_precedence
TICK_CENTS = {"outright": 1250, "calendar_spread": 250}


def _blank(code):
    return {
        "status": code,
        "assigned": [],
        "total_decayed_ticks": 0,
        "claimed_total_ticks": 0,
        "lookahead_count": 0,
        "due_count": 0,
        "discrepancy_ticks": 0,
        "discrepancy_cents": 0,
        "total_decayed_cents": 0,
        "claimed_total_cents": 0,
    }


def _decay(ticks, age, half_life, floor_milli):
    weight = 1000 // (2 ** (age // half_life))
    if weight < floor_milli:
        weight = floor_milli
    magnitude = (abs(ticks) * weight) // 1000
    return magnitude if ticks >= 0 else -magnitude


def decay_signal(packet):
    half_life = packet["half_life_sessions"]
    cadence = packet["cadence_sessions"]
    floor_milli = packet["floor_milli"]
    estimates = packet["estimates"]
    decisions = packet["decisions"]

    if (half_life <= 0 or cadence <= 0 or floor_milli < 0 or floor_milli > 1000):
        return _blank("invalid")

    est_map = {}
    duplicate_est_id = False
    for est_id, fit_session, data_through, fitted_ticks in estimates:
        if est_id <= 0 or fit_session < 0 or data_through < 0:
            return _blank("invalid")
        if est_id in est_map:
            duplicate_est_id = True
        est_map[est_id] = (fit_session, data_through, fitted_ticks)

    seen_dec = set()
    for decision_id, decision_session, est_id, claimed_ticks in decisions:
        if decision_id <= 0 or decision_session < 0 or decision_id in seen_dec:
            return _blank("invalid")
        seen_dec.add(decision_id)

    tick_cents = TICK_CENTS.get(packet["leg"])
    if tick_cents is None:
        return _blank("unknown_leg")

    for decision_id, decision_session, est_id, claimed_ticks in decisions:
        if est_id not in est_map:
            return _blank("unknown_estimate")

    if duplicate_est_id:
        return _blank("invalid")

    assigned = []
    total_decayed = 0
    claimed_total = 0
    lookahead_count = 0
    due_count = 0
    any_lookahead = False
    any_mismatch = False
    any_due = False

    for decision_id, decision_session, est_id, claimed_ticks in decisions:
        fit_session, data_through, fitted_ticks = est_map[est_id]
        if fit_session > decision_session or data_through > fit_session:
            decayed = 0
            verdict = "lookahead"
        else:
            age = decision_session - fit_session
            decayed = _decay(fitted_ticks, age, half_life, floor_milli)
            if claimed_ticks != decayed:
                verdict = "mismatch"
            elif age >= cadence:
                verdict = "reestimate_due"
            else:
                verdict = "ok"
        assigned.append([decision_id, decayed, verdict])
        total_decayed += decayed
        claimed_total += claimed_ticks
        if verdict == "lookahead":
            lookahead_count += 1
            any_lookahead = True
        elif verdict == "mismatch":
            any_mismatch = True
        elif verdict == "reestimate_due":
            due_count += 1
            any_due = True

    assigned.sort(key=lambda row: row[0])
    if any_lookahead:
        status = "lookahead"
    elif any_mismatch:
        status = "value_mismatch"
    elif any_due:
        status = "reestimate_due"
    else:
        status = "ok"

    return {
        "status": status,
        "assigned": assigned,
        "total_decayed_ticks": total_decayed,
        "claimed_total_ticks": claimed_total,
        "lookahead_count": lookahead_count,
        "due_count": due_count,
        "discrepancy_ticks": claimed_total - total_decayed,
        "discrepancy_cents": (claimed_total - total_decayed) * tick_cents,
        "total_decayed_cents": total_decayed * tick_cents,
        "claimed_total_cents": claimed_total * tick_cents,
    }
