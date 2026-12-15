# violates: invalid_precedence_over_unknown_leg
# Q46-04: checks the leg before the enter_cents<=exit_cents / budget<0 invalid
# conditions, so an unknown leg combined with an invalid band or budget returns
# unknown_leg instead of invalid (rule 1 must precede rule 2).
def classify(packet):
    def early(reason):
        return {
            "status": reason,
            "regime": "low",
            "entries": 0,
            "max_range_cents": 0,
            "transitions": [],
        }

    window = packet["window"]
    enter = packet["enter_cents"]
    leave = packet["exit_cents"]
    budget = packet["budget"]
    if window < 1:
        return early("invalid")
    leg = packet["leg"]
    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        return early("unknown_leg")
    if enter <= leave or budget < 0:
        return early("invalid")

    rows = sorted(packet["obs"], key=lambda r: r[0])
    if len(rows) < window:
        return early("warmup")

    regime = "low"
    entries = 0
    peak = 0
    transitions = []
    for i in range(window - 1, len(rows)):
        seg = rows[i - window + 1:i + 1]
        lo = min(px for _, px in seg)
        hi = max(px for _, px in seg)
        span = (hi - lo) * tick_cents
        if span > peak:
            peak = span
        t = rows[i][0]
        if regime == "low" and span >= enter:
            regime = "high"
            entries += 1
            transitions.append([t, "low_to_high"])
        elif regime == "high" and span <= leave:
            regime = "low"
            transitions.append([t, "high_to_low"])

    status = "budget_exceeded" if entries > budget else "ok"
    return {
        "status": status,
        "regime": regime,
        "entries": entries,
        "max_range_cents": peak,
        "transitions": transitions,
    }