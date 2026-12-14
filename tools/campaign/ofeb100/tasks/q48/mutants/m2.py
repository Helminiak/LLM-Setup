# violates: staleness_abstention
def assess(packet):
    def zero(status):
        return {"status": status, "spread_ticks": 0, "excess_ticks": 0,
                "cost_cents": 0, "gross_cents": 0, "net_cents": 0}

    instrument = packet["instrument"]
    side = packet["side"]
    qty = packet["qty"]
    max_age = packet["max_age"]
    baseline = packet["baseline_spread_ticks"]
    if instrument not in ("outright", "calendar_spread") or side not in ("buy", "sell"):
        return zero("invalid")
    if type(qty) is not int or qty <= 0 or max_age < 0 or baseline <= 0:
        return zero("invalid")

    decision = packet["decision_ts"]
    usable = [q for q in packet["quotes"] if q[0] <= decision]
    if not usable:
        return zero("unknown")
    ts, bid, ask = max(usable)
    if decision - ts > max_age + 1000000:
        return zero("stale")

    tick_cents = 1250 if instrument == "outright" else 250
    spread = ask - bid
    excess = spread - baseline
    if excess < 0:
        excess = 0
    cost = qty * spread * tick_cents
    move = packet["forward_move_points"] if side == "buy" else -packet["forward_move_points"]
    gross = qty * move * 5000
    net = gross - cost

    if excess == 0:
        status = "normal"
    elif net > 0:
        status = "signal"
    else:
        status = "cost"
    return {"status": status, "spread_ticks": spread, "excess_ticks": excess,
            "cost_cents": cost, "gross_cents": gross, "net_cents": net}
