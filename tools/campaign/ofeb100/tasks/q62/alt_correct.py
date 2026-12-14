RATES = {"outright": 1250, "calendar_spread": 250}


def _zero(code):
    return {
        "status": code,
        "permanent_ticks": 0,
        "transient_ticks": 0,
        "residual_ticks": 0,
        "permanent_cents": 0,
        "transient_cents": 0,
        "total_cents": 0,
        "assigned": [],
    }


def _geometry_bad(horizon, marks, segments):
    if horizon <= 0 or len(marks) == 0:
        return True
    stamps = [row[0] for row in marks]
    if any(s < 0 for s in stamps) or len(set(stamps)) != len(stamps):
        return True
    keys = []
    for sid, t, delta, labels in segments:
        if t < 0 or sid <= 0:
            return True
        keys.append(sid)
    return len(set(keys)) != len(keys)


def separate(packet):
    horizon = packet["horizon_s"]
    marks = packet["marks"]
    segments = packet["segments"]
    if _geometry_bad(horizon, marks, segments):
        return _zero("invalid")

    rate = RATES.get(packet["leg"])
    if rate is None:
        return _zero("unknown_leg")

    label_sets = [set(row[3]) for row in segments]
    if any({"transient", "permanent"} <= ls for ls in label_sets):
        return _zero("overlap")
    if any(not (ls <= {"transient", "permanent"}) for ls in label_sets):
        return _zero("unknown_class")
    if any(len(ls) == 0 for ls in label_sets):
        return _zero("unclassified")
    if any(seg[1] >= horizon for seg, ls in zip(segments, label_sets) if "transient" in ls):
        return _zero("label_time_conflict")

    settled_t, settled_px = sorted(marks, key=lambda row: row[0])[-1]
    observed = settled_px - packet["pre_tick"]
    if sum(row[2] for row in segments) != observed:
        return _zero("imbalance")

    perm = sum(row[2] for row, ls in zip(segments, label_sets) if "transient" not in ls)
    tran = sum(row[2] for row, ls in zip(segments, label_sets) if "transient" in ls)
    listing = sorted(
        [[row[0], "transient" if "transient" in ls else "permanent"]
         for row, ls in zip(segments, label_sets)],
        key=lambda pair: pair[0],
    )
    return {
        "status": "ok",
        "permanent_ticks": perm,
        "transient_ticks": tran,
        "residual_ticks": observed - perm - tran,
        "permanent_cents": perm * rate,
        "transient_cents": tran * rate,
        "total_cents": observed * rate,
        "assigned": listing,
    }
