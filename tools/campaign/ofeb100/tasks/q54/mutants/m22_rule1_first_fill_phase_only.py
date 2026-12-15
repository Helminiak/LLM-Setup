# violates: rule1_invalid_validation
def attribute(packet):
    def early(status):
        return {"status": status, "arrival": 0, "impact": 0, "timing": 0, "shortfall": 0}

    side = packet["side"]
    qty = packet["qty"]
    fills = packet["fills"]
    phases = packet["phases"]
    prices_ok = all(packet[k] > 0 for k in ("decision_px", "arrival_px", "close_px"))
    first_fill_ok = (not fills) or (fills[0][2] >= 1 and fills[0][1] > 0)
    first_phase_ok = (not phases) or (
        phases[0][0] < phases[0][1] and phases[0][2] in ("impact", "timing"))
    if (side not in (1, -1) or qty < 1 or not prices_ok
            or not first_fill_ok or not first_phase_ok):
        return early("invalid")

    leg = packet["leg"]
    if leg not in ("outright", "calendar_spread"):
        return early("unknown_leg")
    tick_cents = 1250 if leg == "outright" else 250

    dt, at, ct = packet["decision_t"], packet["arrival_t"], packet["close_t"]
    if dt > at or at > ct or any(t < at or t > ct for t, _, _ in fills):
        return early("causality")

    for i in range(len(phases)):
        a0, a1, _ = phases[i]
        for j in range(i + 1, len(phases)):
            b0, b1, _ = phases[j]
            if a0 < b1 and b0 < a1:
                return early("overlap")

    def phase_of(t):
        for a, b, kind in phases:
            if a <= t < b:
                return kind
        return None

    labels = []
    for t, _, _ in fills:
        kind = phase_of(t)
        if kind is None:
            return early("unclassified")
        labels.append(kind)

    filled = sum(q for _, _, q in fills)
    if filled > qty:
        return early("overfill")

    ap = packet["arrival_px"]
    dp = packet["decision_px"]
    cp = packet["close_px"]
    arrival_ticks = qty * (ap - dp)
    impact_ticks = 0
    timing_ticks = (qty - filled) * (cp - ap)
    shortfall_ticks = (qty - filled) * (cp - dp)
    for (_, px, q), kind in zip(fills, labels):
        shortfall_ticks += q * (px - dp)
        if kind == "impact":
            impact_ticks += q * (px - ap)
        else:
            timing_ticks += q * (px - ap)

    return {
        "status": "ok",
        "arrival": side * tick_cents * arrival_ticks,
        "impact": side * tick_cents * impact_ticks,
        "timing": side * tick_cents * timing_ticks,
        "shortfall": side * tick_cents * shortfall_ticks,
    }
