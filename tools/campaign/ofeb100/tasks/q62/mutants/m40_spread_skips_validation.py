# violates: validation_precedence
def separate(packet):
    def early(code):
        return {"status": code, "permanent_ticks": 0, "transient_ticks": 0,
                "residual_ticks": 0, "permanent_cents": 0, "transient_cents": 0,
                "total_cents": 0, "assigned": []}

    marks = packet["marks"]
    segments = packet["segments"]

    # Wrong branch: calendar_spread skips rule 1 and rules 3-7 validation entirely.
    if packet["leg"] == "calendar_spread":
        tick_cents = 250
        settled = max(marks, key=lambda row: row[0])
        observed = settled[1] - packet["pre_tick"]
        assigned = []
        permanent_ticks = 0
        transient_ticks = 0
        for seg in segments:
            if "transient" in seg[3]:
                label = "transient"
                transient_ticks += seg[2]
            else:
                label = "permanent"
                permanent_ticks += seg[2]
            assigned.append([seg[0], label])
        assigned.sort(key=lambda row: row[0])
        return {"status": "ok",
                "permanent_ticks": permanent_ticks,
                "transient_ticks": transient_ticks,
                "residual_ticks": observed - permanent_ticks - transient_ticks,
                "permanent_cents": permanent_ticks * tick_cents,
                "transient_cents": transient_ticks * tick_cents,
                "total_cents": observed * tick_cents,
                "assigned": assigned}

    horizon = packet["horizon_s"]
    if horizon <= 0 or not marks:
        return early("invalid")
    times = set()
    for t, tick in marks:
        if t < 0 or t in times:
            return early("invalid")
        times.add(t)
    ids = set()
    for seg in segments:
        if seg[1] < 0 or seg[0] <= 0 or seg[0] in ids:
            return early("invalid")
        ids.add(seg[0])

    leg = packet["leg"]
    if leg == "outright":
        tick_cents = 1250
    else:
        return early("unknown_leg")

    for seg in segments:
        classes = set(seg[3])
        if "transient" in classes and "permanent" in classes:
            return early("overlap")
    for seg in segments:
        for label in seg[3]:
            if label != "transient" and label != "permanent":
                return early("unknown_class")
    for seg in segments:
        if not seg[3]:
            return early("unclassified")
    for seg in segments:
        if "transient" in seg[3] and seg[1] >= horizon:
            return early("label_time_conflict")

    settled = max(marks, key=lambda row: row[0])
    observed = settled[1] - packet["pre_tick"]
    delta_sum = 0
    for seg in segments:
        delta_sum += seg[2]
    if delta_sum != observed:
        return early("imbalance")

    assigned = []
    permanent_ticks = 0
    transient_ticks = 0
    for seg in segments:
        if "transient" in seg[3]:
            label = "transient"
            transient_ticks += seg[2]
        else:
            label = "permanent"
            permanent_ticks += seg[2]
        assigned.append([seg[0], label])
    assigned.sort(key=lambda row: row[0])
    residual = observed - permanent_ticks - transient_ticks
    return {"status": "ok",
            "permanent_ticks": permanent_ticks,
            "transient_ticks": transient_ticks,
            "residual_ticks": residual,
            "permanent_cents": permanent_ticks * tick_cents,
            "transient_cents": transient_ticks * tick_cents,
            "total_cents": observed * tick_cents,
            "assigned": assigned}
