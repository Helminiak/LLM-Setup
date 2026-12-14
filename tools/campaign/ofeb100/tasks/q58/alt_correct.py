from functools import cmp_to_key


def _order(left, right):
    a = left[4] * right[5]
    b = right[4] * left[5]
    if a != b:
        return -1 if a < b else 1
    if left[0] != right[0]:
        return -1 if left[0] < right[0] else 1
    return 0


def screen(packet):
    def fail(code):
        return {"status": code, "family_size": 0, "cutoff_rank": 0,
                "rejected": [], "retained": [], "thin": [], "rejected_cents": 0}

    rows = packet["family"]
    qn = packet["q_num"]
    qd = packet["q_den"]
    if qd <= 0 or qn < 0 or qn > qd:
        return fail("invalid")
    floor = packet["min_events"]
    if floor < 0 or len(rows) == 0:
        return fail("invalid")
    seen = set()
    for row in rows:
        if row[0] <= 0 or row[0] in seen:
            return fail("invalid")
        seen.add(row[0])
    for vid, leg, edge, events, pn, pd in rows:
        if events <= 0 or pd <= 0 or pn < 0 or pn > pd:
            return fail("invalid")
    for vid, leg, edge, events, pn, pd in rows:
        if leg not in ("outright", "calendar_spread"):
            return fail("unknown_leg")

    total = len(rows)
    thin = sorted(r[0] for r in rows if r[3] < floor)
    tested = sorted((r for r in rows if r[3] >= floor),
                    key=cmp_to_key(_order))

    accepted = 0
    for at, row in enumerate(tested, 1):
        # p = pn/pd, threshold = (at/total) * (qn/qd)
        if row[4] * total * qd <= at * qn * row[5]:
            accepted = at

    worth = {"outright": 1250, "calendar_spread": 250}
    rejected = []
    retained = []
    cents = 0
    for at, row in enumerate(tested, 1):
        if at > accepted:
            retained.append(row[0])
        else:
            rejected.append(row[0])
            cents = cents + row[2] * row[3] * worth[row[1]]
    rejected.sort()
    retained.sort()
    return {"status": "discoveries" if rejected else "none",
            "family_size": total, "cutoff_rank": accepted,
            "rejected": rejected, "retained": retained, "thin": thin,
            "rejected_cents": cents}
