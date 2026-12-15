# violates: rule_1_precedence
def screen(packet):
    def early(code):
        return {"status": code, "family_size": 0, "cutoff_rank": 0,
                "rejected": [], "retained": [], "thin": [], "rejected_cents": 0}

    qn = packet["q_num"]
    qd = packet["q_den"]
    floor = packet["min_events"]
    family = packet["family"]
    ids = set()
    for vid, leg, edge, events, pn, pd in family:
        if vid in ids:
            return early("invalid")
        ids.add(vid)
    for vid, leg, edge, events, pn, pd in family:
        if leg != "outright" and leg != "calendar_spread":
            return early("unknown_leg")
    if qd <= 0 or qn < 0 or qn > qd or floor < 0 or not family:
        return early("invalid")
    for vid, leg, edge, events, pn, pd in family:
        if vid <= 0 or events <= 0 or pd <= 0 or pn < 0 or pn > pd:
            return early("invalid")

    m = len(family)
    thin = []
    tested = []
    for row in family:
        if row[3] < floor:
            thin.append(row[0])
        else:
            tested.append(row)

    # exact rational ordering of p-values, ties by ascending variant_id
    ordered = []
    remaining = list(tested)
    while remaining:
        best = 0
        for i in range(1, len(remaining)):
            a = remaining[i]
            b = remaining[best]
            lhs = a[4] * b[5]
            rhs = b[4] * a[5]
            if lhs < rhs or (lhs == rhs and a[0] < b[0]):
                best = i
        ordered.append(remaining.pop(best))

    cutoff = 0
    for pos, row in enumerate(ordered, 1):
        if row[4] * m * qd <= pos * qn * row[5]:
            cutoff = pos

    tick = {"outright": 1250, "calendar_spread": 250}
    rejected = []
    retained = []
    cents = 0
    for pos, row in enumerate(ordered, 1):
        if pos <= cutoff:
            rejected.append(row[0])
            cents += row[2] * row[3] * tick[row[1]]
        else:
            retained.append(row[0])
    rejected.sort()
    retained.sort()
    thin.sort()
    return {"status": "discoveries" if rejected else "none",
            "family_size": m, "cutoff_rank": cutoff,
            "rejected": rejected, "retained": retained, "thin": thin,
            "rejected_cents": cents}
