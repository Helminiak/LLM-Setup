def classify(packet):
    def blank(code):
        return {"status": code, "regime": "low", "entries": 0,
                "max_range_cents": 0, "transitions": []}

    w = packet["window"]
    hi_gate = packet["enter_cents"]
    lo_gate = packet["exit_cents"]
    cap = packet["budget"]
    if w <= 0 or hi_gate <= lo_gate or cap < 0:
        return blank("invalid")
    ticks = {"outright": 1250, "calendar_spread": 250}.get(packet["leg"])
    if ticks is None:
        return blank("unknown_leg")

    series = sorted(packet["obs"], key=lambda r: r[0])
    if len(series) < w:
        return blank("warmup")

    state = "low"
    count = 0
    widest = 0
    moves = []
    for end in range(w - 1, len(series)):
        block = [p for _, p in series[end - (w - 1):end + 1]]
        cents = (max(block) - min(block)) * ticks
        widest = max(widest, cents)
        stamp = series[end][0]
        if state == "low":
            if cents >= hi_gate:
                state = "high"
                count += 1
                moves.append([stamp, "low_to_high"])
        elif cents <= lo_gate:
            state = "low"
            moves.append([stamp, "high_to_low"])

    return {"status": "budget_exceeded" if count > cap else "ok",
            "regime": state, "entries": count, "max_range_cents": widest,
            "transitions": moves}
