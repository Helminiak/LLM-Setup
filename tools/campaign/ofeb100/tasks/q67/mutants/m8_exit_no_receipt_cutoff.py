# violates: causal_marks
def mark(leg, is_exit=False):
    t = leg["decision_time_ns"]
    eligible = [(m["event_time_ns"], m["recv_time_ns"], m["price"])
                for m in leg["marks"]
                if (is_exit or m["recv_time_ns"] <= t) and t - m["event_time_ns"] <= 100]
    return max(eligible)[2] if eligible else None


def attribute(trade):
    seen = set()
    q = cash = 0
    for f in trade["fills"]:
        if f["id"] in seen:
            continue
        seen.add(f["id"])
        amount = f["qty"] * f["price"]
        if f["leg"] == "entry":
            q += f["qty"]
            cash -= amount
        else:
            cash += amount

    unit = 1250 * trade["direction"]
    gross = cash * unit
    cost = 1250 * q
    net = gross - cost
    start, end = mark(trade["entry"]), mark(trade["exit"], True)
    signal = execution = None
    if start is None:
        effect = "missing_entry"
    elif end is None:
        effect = "missing_exit"
    else:
        signal = unit * q * (end - start) - cost
        execution = net - signal
        if execution == 0:
            effect = "neutral"
        elif execution > 0:
            effect = "rescued" if signal <= 0 <= net else "helped"
        else:
            effect = "eroded" if net <= 0 <= signal else "hurt"
    return dict(qty=q, gross_cents=gross, cost_cents=cost, net_cents=net,
                signal_cents=signal, execution_cents=execution, effect=effect)
