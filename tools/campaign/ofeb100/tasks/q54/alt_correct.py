def attribute(packet):
    blank = {"status": "", "arrival": 0, "impact": 0, "timing": 0, "shortfall": 0}

    def reject(code):
        out = dict(blank)
        out["status"] = code
        return out

    fills = packet["fills"]
    phases = packet["phases"]
    bad = packet["side"] not in (-1, 1) or packet["qty"] <= 0
    for key in ("decision_px", "arrival_px", "close_px"):
        if packet[key] <= 0:
            bad = True
    for row in fills:
        if row[1] <= 0 or row[2] <= 0:
            bad = True
    for row in phases:
        if row[0] >= row[1] or row[2] not in ("impact", "timing"):
            bad = True
    if bad:
        return reject("invalid")

    tick = {"outright": 1250, "calendar_spread": 250}.get(packet["leg"])
    if tick is None:
        return reject("unknown_leg")

    d_time = packet["decision_t"]
    a_time = packet["arrival_t"]
    c_time = packet["close_t"]
    if d_time > a_time or a_time > c_time:
        return reject("causality")
    for t, _, _ in fills:
        if t < a_time or t > c_time:
            return reject("causality")

    ordered = sorted((p[0], p[1]) for p in phases)
    for k in range(1, len(ordered)):
        if ordered[k][0] < ordered[k - 1][1]:
            return reject("overlap")

    tag = {}
    for t, _, _ in fills:
        hits = [p[2] for p in phases if p[0] <= t < p[1]]
        if not hits:
            return reject("unclassified")
        tag[t] = hits[0]

    total_q = sum(row[2] for row in fills)
    if total_q > packet["qty"]:
        return reject("overfill")

    s = packet["side"]
    d = packet["decision_px"]
    a = packet["arrival_px"]
    c = packet["close_px"]
    q = packet["qty"]
    filled = 0
    impact_ticks = 0
    timing_ticks = 0
    realised_ticks = 0
    for t, px, amount in fills:
        filled += amount
        realised_ticks += amount * (px - d)
        delta = amount * (px - a)
        if tag[t] == "impact":
            impact_ticks += delta
        else:
            timing_ticks += delta
    timing_ticks += (q - filled) * (c - a)
    realised_ticks += (q - filled) * (c - d)
    arrival_ticks = q * (a - d)
    return {
        "status": "ok",
        "arrival": s * tick * arrival_ticks,
        "impact": s * tick * impact_ticks,
        "timing": s * tick * timing_ticks,
        "shortfall": s * tick * realised_ticks,
    }
