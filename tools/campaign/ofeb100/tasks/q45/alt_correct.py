def _ok_int(x):
    return type(x) is int


def _empty(reason, times=None, intervals=0):
    return {"status": "abstain", "reason": reason, "realised_var_ticks2": 0, "implied_var_ticks2": 0, "intervals": intervals, "used_event_times_ns": list(times or [])}


def assess(payload):
    required = ["decision_time_ns", "max_market_age_ns", "min_intervals", "divergence_num", "divergence_den"]
    if not isinstance(payload, dict) or any(not _ok_int(payload.get(k)) for k in required):
        return _empty("invalid_observation")
    decision = payload["decision_time_ns"]
    age = payload["max_market_age_ns"]
    need = payload["min_intervals"]
    top = payload["divergence_num"]
    bottom = payload["divergence_den"]
    if age < 0 or need < 1 or top < 1 or bottom < 1:
        return _empty("invalid_observation")
    source = payload.get("observations")
    if type(source) is not list:
        return _empty("invalid_observation")
    by_time = {}
    bad = False
    for item in source:
        if not isinstance(item, dict):
            bad = True
            continue
        names = ("event_time_ns", "recv_time_ns", "price_tick", "implied_move_ticks")
        if any(not _ok_int(item.get(name)) for name in names):
            bad = True
            continue
        t = item["event_time_ns"]
        r = item["recv_time_ns"]
        p = item["price_tick"]
        q = item["implied_move_ticks"]
        if t > decision or r > decision or decision - t > age:
            continue
        if r < t or q < 0:
            bad = True
            continue
        old = by_time.get(t)
        if old is not None:
            if (old[1], old[2]) != (p, q):
                return _empty("conflicting_market_observations", sorted(by_time))
            if r < old[0]:
                by_time[t] = (r, p, q)
        else:
            by_time[t] = (r, p, q)
    ordered = sorted(by_time.items())
    times = [t for t, _ in ordered]
    if bad:
        return _empty("invalid_observation", times)
    if not ordered:
        return _empty("no_causal_observations")
    count = len(ordered) - 1
    if count < need:
        return _empty("insufficient_intervals", times, count)
    rv = sum((ordered[i + 1][1][1] - ordered[i][1][1]) ** 2 for i in range(count))
    iv = sum(ordered[i][1][2] ** 2 for i in range(count))
    yes = rv * bottom >= iv * top
    return {"status": "divergence" if yes else "aligned", "reason": "realised_above_implied" if yes else "within_implied", "realised_var_ticks2": rv, "implied_var_ticks2": iv, "intervals": count, "used_event_times_ns": times}

