LEG_TICK_CENTS = {"outright": 1250, "calendar_spread": 250}


def _zero_result(code):
    return dict(status=code, assigned=[], total_decayed_ticks=0,
                claimed_total_ticks=0, lookahead_count=0, due_count=0,
                discrepancy_ticks=0, discrepancy_cents=0,
                total_decayed_cents=0, claimed_total_cents=0)


def _weighted(ticks, age_sessions, half_life, floor_milli):
    halvings = age_sessions // half_life
    w = 1000 // (2 ** halvings)
    if w < floor_milli:
        w = floor_milli
    sign = -1 if ticks < 0 else 1
    return sign * ((ticks * sign) * w // 1000)


def decay_signal(packet):
    H = packet["half_life_sessions"]
    C = packet["cadence_sessions"]
    F = packet["floor_milli"]
    if H < 1 or C < 1 or F < 0 or F > 1000:
        return _zero_result("invalid")

    estimates = {}
    for row in packet["estimates"]:
        eid, fit, through, val = row
        if eid < 1 or fit < 0 or through < 0 or eid in estimates:
            return _zero_result("invalid")
        estimates[eid] = (fit, through, val)

    used_ids = set()
    for row in packet["decisions"]:
        did, t, eid, claim = row
        if did < 1 or t < 0 or did in used_ids:
            return _zero_result("invalid")
        used_ids.add(did)

    leg_rate = LEG_TICK_CENTS.get(packet["leg"])
    if leg_rate is None:
        return _zero_result("unknown_leg")

    for row in packet["decisions"]:
        if row[2] not in estimates:
            return _zero_result("unknown_estimate")

    rows = []
    counts = {"lookahead": 0, "reestimate_due": 0}
    mismatch_seen = False
    total_pit = 0
    total_claim = 0

    for did, t, eid, claim in sorted(packet["decisions"], key=lambda r: r[0]):
        fit, through, val = estimates[eid]
        if fit > t or through > fit:
            pit = 0
            tag = "lookahead"
            counts["lookahead"] += 1
        else:
            pit = _weighted(val, t - fit, H, F)
            if claim != pit:
                tag = "mismatch"
                mismatch_seen = True
            elif t - fit >= C:
                tag = "reestimate_due"
                counts["reestimate_due"] += 1
            else:
                tag = "ok"
        rows.append([did, pit, tag])
        total_pit += pit
        total_claim += claim

    if counts["lookahead"]:
        status = "lookahead"
    elif mismatch_seen:
        status = "value_mismatch"
    elif counts["reestimate_due"]:
        status = "reestimate_due"
    else:
        status = "ok"

    return {
        "status": status,
        "assigned": rows,
        "total_decayed_ticks": total_pit,
        "claimed_total_ticks": total_claim,
        "lookahead_count": counts["lookahead"],
        "due_count": counts["reestimate_due"],
        "discrepancy_ticks": total_claim - total_pit,
        "discrepancy_cents": (total_claim - total_pit) * leg_rate,
        "total_decayed_cents": total_pit * leg_rate,
        "claimed_total_cents": total_claim * leg_rate,
    }
