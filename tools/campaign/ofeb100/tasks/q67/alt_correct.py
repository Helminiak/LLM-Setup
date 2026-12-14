def attribute(trade):
    legs = ("entry", "exit")
    unique = {r["id"]: r for r in trade["fills"]}.values()
    size = sum(r["qty"] for r in unique if r["leg"] == "exit")
    scale = {"exit": trade["direction"] * 1250, "entry": -trade["direction"] * 1250}
    gross = sum(scale[r["leg"]] * r["qty"] * r["price"] for r in unique)
    fee = size * 1250
    result = dict(qty=size, gross_cents=gross, cost_cents=fee, net_cents=gross-fee,
                  signal_cents=None, execution_cents=None)
    delta = 0
    for side in legs:
        decision = trade[side]["decision_time_ns"]
        ordered = sorted(trade[side]["marks"],
                         key=lambda m: (m["event_time_ns"], m["recv_time_ns"]),
                         reverse=True)
        for m in ordered:
            if decision - 100 <= m["event_time_ns"] <= m["recv_time_ns"] <= decision:
                benchmark = m["price"]
                break
        else:
            result["effect"] = "missing_" + side
            return result
        for r in unique:
            if r["leg"] == side:
                delta += (r["price"] - benchmark) * r["qty"] * scale[side]

    actual = result["net_cents"]
    model = actual - delta
    sign_change = (model > 0) != (actual > 0) or (model < 0) != (actual < 0)
    labels = ("eroded", "neutral", "rescued") if sign_change else ("hurt", "neutral", "helped")
    result.update(signal_cents=model, execution_cents=delta,
                  effect=labels[1 + (delta > 0) - (delta < 0)])
    return result
