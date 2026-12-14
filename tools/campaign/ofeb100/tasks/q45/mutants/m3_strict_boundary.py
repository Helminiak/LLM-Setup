# violates: inclusive_divergence_boundary
def assess(payload):
    rows = sorted([x for x in payload["observations"] if x["event_time_ns"] <= payload["decision_time_ns"] and x["recv_time_ns"] <= payload["decision_time_ns"] and payload["decision_time_ns"] - x["event_time_ns"] <= payload["max_market_age_ns"]], key=lambda x: x["event_time_ns"])
    if len(rows) - 1 < payload["min_intervals"]:
        return {"status": "abstain", "reason": "insufficient_intervals", "realised_var_ticks2": 0, "implied_var_ticks2": 0, "intervals": max(0, len(rows) - 1), "used_event_times_ns": [x["event_time_ns"] for x in rows]}
    rv = sum((b["price_tick"] - a["price_tick"]) ** 2 for a, b in zip(rows, rows[1:]))
    iv = sum(a["implied_move_ticks"] ** 2 for a in rows[:-1])
    yes = rv * payload["divergence_den"] > iv * payload["divergence_num"]
    return {"status": "divergence" if yes else "aligned", "reason": "realised_above_implied" if yes else "within_implied", "realised_var_ticks2": rv, "implied_var_ticks2": iv, "intervals": len(rows) - 1, "used_event_times_ns": [x["event_time_ns"] for x in rows]}

