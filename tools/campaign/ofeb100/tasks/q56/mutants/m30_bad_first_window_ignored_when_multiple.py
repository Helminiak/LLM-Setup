# violates: session_boundary_rule
# Spec rule 1 requires invalid when ANY session window has start >= end, including a
# first window when other windows exist; this mutant skips validation of the first
# ordered window whenever there is more than one window.
def reconcile(packet):
    def early(code):
        return {"status": code, "used": [], "reassigned": [], "unmapped": [], "cents": 0}

    limit = packet["skew_limit"]
    sessions = packet["sessions"]
    if limit < 0 or not sessions:
        return early("invalid")
    ordered = sorted(sessions, key=lambda row: row[1])
    seen = set()
    previous_end = None
    for i, (sid, start, end) in enumerate(ordered):
        if (start >= end and not (i == 0 and len(ordered) > 1)) or sid in seen:
            return early("invalid")
        if previous_end is not None and start < previous_end:
            return early("invalid")
        seen.add(sid)
        previous_end = end

    leg = packet["leg"]
    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        return early("unknown_leg")

    offset = packet["offset"]
    if abs(offset) > limit:
        return early("skew_exceeded")

    used = []
    reassigned = []
    unmapped = []
    cents = 0
    first_start = ordered[0][1]
    last_end = ordered[-1][2]
    for ident, source, t, claimed, qty, px in packet["reports"]:
        tc = t if source == "exchange" else t - offset
        assigned = None
        for sid, start, end in ordered:
            if start <= tc < end:
                assigned = sid
                break
        if assigned is None:
            if tc < first_start:
                reason = "before_open"
            elif tc >= last_end:
                reason = "after_close"
            else:
                reason = "gap"
            unmapped.append([ident, reason])
        else:
            cents += qty * px * tick_cents
            if assigned == claimed:
                used.append(ident)
            else:
                reassigned.append([ident, claimed, assigned])

    used.sort()
    reassigned.sort(key=lambda row: row[0])
    unmapped.sort(key=lambda row: row[0])
    status = "ok" if not unmapped else "partial"
    return {"status": status, "used": used, "reassigned": reassigned,
            "unmapped": unmapped, "cents": cents}
