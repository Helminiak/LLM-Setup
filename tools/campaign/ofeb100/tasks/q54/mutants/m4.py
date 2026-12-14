# violates: exact_sum
def attribute(packet):
    def early(status):
        return {"status": status, "arrival": 0, "impact": 0, "timing": 0, "shortfall": 0}

    side = packet["side"]
    qty = packet["qty"]
    fills = packet["fills"]
    phases = packet["phases"]
    prices_ok = all(packet[k] > 0 for k in ("decision_px", "arrival_px", "close_px"))
    phases_ok = all(a < b and kind in ("impact", "timing") for a, b, kind in phases)
    if (side not in (1, -1) or qty < 1 or not prices_ok
            or any(q < 1 or px <= 0 for _, px, q in fills) or not phases_ok):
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
    ap, dp, cp = packet["arrival_px"], packet["decision_px"], packet["close_px"]
    arrival_ticks = qty * (ap - dp)
    impact_ticks = 0
    # unfilled opportunity measured from decision instead of arrival: double counts arrival
    timing_ticks = (qty - filled) * (cp - dp)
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
