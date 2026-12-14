RULES = ("min", "max", "mean_floor", "mean_ceil",
         "median_low", "median_high", "midrange_floor", "midrange_ceil")
TICK_CENTS = {"outright": 1250, "calendar_spread": 250}


def _zeros(code):
    return {"status": code, "admissible_ids": [], "chosen_id": 0, "chosen_rule": "",
            "estimate_ticks": 0, "estimate_cents": 0, "direction": "",
            "observation_count": 0, "observation_sum_ticks": 0,
            "signed_bias_num": 0, "signed_bias_den": 0}


def _ceil_div(a, b):
    return -((-a) // b)


def _bad_ids(rows):
    seen = set()
    for row in rows:
        ident = row[0]
        if ident <= 0 or ident in seen:
            return True
        seen.add(ident)
    return False


def _rule_value(rule, xs, total, n):
    xs = sorted(xs)
    if rule == "min":
        return xs[0]
    if rule == "max":
        return xs[-1]
    if rule == "mean_floor":
        return total // n
    if rule == "mean_ceil":
        return _ceil_div(total, n)
    if rule == "median_low":
        return xs[(n - 1) // 2]
    if rule == "median_high":
        return xs[n // 2]
    if rule == "midrange_floor":
        return (xs[0] + xs[-1]) // 2
    if rule == "midrange_ceil":
        return _ceil_div(xs[0] + xs[-1], 2)
    raise KeyError(rule)


def choose_estimator(packet):
    obs = packet["observations"]
    ests = packet["estimators"]
    if _bad_ids(obs) or _bad_ids(ests) or packet["min_n"] <= 0:
        return _zeros("invalid")
    rate = TICK_CENTS.get(packet["leg"])
    if rate is None:
        return _zeros("unknown_leg")
    wanted = packet["bias_direction"]
    if wanted not in ("upward", "downward", "none"):
        return _zeros("unknown_bias")
    n = len(obs)
    if n < packet["min_n"]:
        return _zeros("insufficient_sample")
    if any(rule not in RULES for _, rule in ests):
        return _zeros("unknown_estimator")

    xs = [t for _, t in obs]
    total = sum(xs)
    hits = []
    for est_id, rule in ests:
        val = _rule_value(rule, xs, total, n)
        diff = n * val - total
        side = "upward" if diff > 0 else ("downward" if diff < 0 else "none")
        if side == wanted:
            hits.append((est_id, rule, val, side, diff))
    if not hits:
        return _zeros("no_admissible_estimator")
    hits.sort()
    pick = hits[0]
    return {"status": "ok",
            "admissible_ids": [h[0] for h in hits],
            "chosen_id": pick[0],
            "chosen_rule": pick[1],
            "estimate_ticks": pick[2],
            "estimate_cents": pick[2] * rate,
            "direction": pick[3],
            "observation_count": n,
            "observation_sum_ticks": total,
            "signed_bias_num": pick[4],
            "signed_bias_den": n}
