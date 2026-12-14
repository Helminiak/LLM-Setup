def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def assess(payload):
    fields = ("decision_time_ns", "max_market_age_ns", "min_intervals",
              "divergence_num", "divergence_den")
    if not isinstance(payload, dict) or any(not _is_int(payload.get(k)) for k in fields):
        return {"status": "abstain", "reason": "invalid_observation", "realised_var_ticks2": 0, "implied_var_ticks2": 0, "intervals": 0, "used_event_times_ns": []}
    decision = payload["decision_time_ns"]
    age = payload["max_market_age_ns"]
    minimum = payload["min_intervals"]
    numerator = payload["divergence_num"]
    denominator = payload["divergence_den"]
    if age < 0 or minimum < 1 or numerator < 1 or denominator < 1:
        return {"status": "abstain", "reason": "invalid_observation", "realised_var_ticks2": 0, "implied_var_ticks2": 0, "intervals": 0, "used_event_times_ns": []}
    rows = payload.get("observations")
    if not isinstance(rows, list):
        return {"status": "abstain", "reason": "invalid_observation", "realised_var_ticks2": 0, "implied_var_ticks2": 0, "intervals": 0, "used_event_times_ns": []}
    chosen = {}
    invalid = False
    for row in rows:
        if not isinstance(row, dict):
            invalid = True
            continue
        keys = ("event_time_ns", "recv_time_ns", "price_tick", "implied_move_ticks")
        if any(not _is_int(row.get(k)) for k in keys):
            invalid = True
            continue
        event = row["event_time_ns"]
        recv = row["recv_time_ns"]
        price = row["price_tick"]
        implied = row["implied_move_ticks"]
        in_scope = event <= decision and recv <= decision and decision - event <= age
        if not in_scope:
            continue
        if recv < event or implied < 0:
            invalid = True
            continue
        prior = chosen.get(event)
        if prior is not None and (prior["price_tick"] != price or prior["implied_move_ticks"] != implied):
            return {"status": "abstain", "reason": "conflicting_market_observations", "realised_var_ticks2": 0, "implied_var_ticks2": 0, "intervals": 0, "used_event_times_ns": sorted(chosen)}
        if prior is None or recv < prior["recv_time_ns"]:
            chosen[event] = {"recv_time_ns": recv, "price_tick": price, "implied_move_ticks": implied}
    times = sorted(chosen)
    if invalid:
        return {"status": "abstain", "reason": "invalid_observation", "realised_var_ticks2": 0, "implied_var_ticks2": 0, "intervals": 0, "used_event_times_ns": times}
    if not times:
        return {"status": "abstain", "reason": "no_causal_observations", "realised_var_ticks2": 0, "implied_var_ticks2": 0, "intervals": 0, "used_event_times_ns": []}
    intervals = len(times) - 1
    if intervals < minimum:
        return {"status": "abstain", "reason": "insufficient_intervals", "realised_var_ticks2": 0, "implied_var_ticks2": 0, "intervals": intervals, "used_event_times_ns": times}
    realised = 0
    implied_total = 0
    for left, right in zip(times, times[1:]):
        realised += (chosen[right]["price_tick"] - chosen[left]["price_tick"]) ** 2
        implied_total += chosen[left]["implied_move_ticks"] ** 2
    divergent = realised * denominator >= implied_total * numerator
    return {"status": "divergence" if divergent else "aligned", "reason": "realised_above_implied" if divergent else "within_implied", "realised_var_ticks2": realised, "implied_var_ticks2": implied_total, "intervals": intervals, "used_event_times_ns": times}

