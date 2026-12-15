def assess(p):
    def blank(label):
        return {"status": label, "spread_ticks": 0, "excess_ticks": 0,
                "cost_cents": 0, "gross_cents": 0, "net_cents": 0}

    if p["instrument"] not in ("calendar_spread", "outright"):
        return blank("invalid")
    if p["side"] not in ("sell", "buy"):
        return blank("invalid")
    if type(p["qty"]) is not int or p["qty"] < 1 or p["max_age"] < 0 or p["baseline_spread_ticks"] < 1:
        return blank("invalid")

    causal = sorted([row for row in p["quotes"] if row[0] <= p["decision_ts"]])
    if len(causal) == 0:
        return blank("unknown")
    when, lo, hi = causal[-1]
    if p["decision_ts"] - when > p["max_age"]:
        return blank("stale")

    unit = 250 if p["instrument"] == "calendar_spread" else 1250
    width = hi - lo
    over = width - p["baseline_spread_ticks"]
    if over < 0:
        over = 0
    charge = p["qty"] * width * unit
    direction = 1 if p["side"] == "buy" else -1
    if p["instrument"] == "calendar_spread":
        basis = p["forward_spread_ticks"]
        scale = 250
    else:
        basis = p["forward_move_points"]
        scale = 5000
    reward = p["qty"] * basis * direction * scale
    residual = reward - charge

    if over == 0:
        state = "normal"
    elif residual > 0:
        state = "signal"
    else:
        state = "cost"
    return {"status": state, "spread_ticks": width, "excess_ticks": over,
            "cost_cents": charge, "gross_cents": reward, "net_cents": residual}
