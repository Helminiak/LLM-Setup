# violates: window_lt1_invalid
# q46-01: rule 1 window guard weakened from "window < 1" to "window == 0", so a
# negative window slips past the invalid check. The added warmup guard routes it to
# "warmup" (the bare "window == 0" guard would crash in the rolling loop instead,
# and a crash is not a valid falsification signal).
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
    if window == 0 or enter <= leave or budget < 0:
        return early("invalid")
    leg = packet["leg"]
    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        return early("unknown_leg")

    rows = sorted(packet["obs"], key=lambda r: r[0])
    if len(rows) < window or window < 0:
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