# violates: validation_precedence
# Spec rule 2 requires unknown_leg whenever leg is neither outright nor calendar_spread,
# independently of offset and skew_limit; this mutant recognizes unknown_leg only in the
# skew-exceeded branch and silently treats an unknown leg as outright within the limit.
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
    for sid, start, end in ordered:
        if start >= end or sid in seen:
            return early("invalid")
        if previous_end is not None and start < previous_end:
            return early("invalid")
        seen.add(sid)
        previous_end = end

    leg = packet["leg"]
    offset = packet["offset"]
    if abs(offset) > limit:
        if leg not in ("outright", "calendar_spread"):
            return early("unknown_leg")
        return early("skew_exceeded")
    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        tick_cents = 1250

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
