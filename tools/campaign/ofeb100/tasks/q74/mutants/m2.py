# violates: estimator_selection
VALID_RULES = ("min", "max", "mean_floor", "mean_ceil",
                "median_low", "median_high", "midrange_floor", "midrange_ceil")


def choose_estimator(packet):
    def early(code):
        return {"status": code, "admissible_ids": [], "chosen_id": 0, "chosen_rule": "",
                "estimate_ticks": 0, "estimate_cents": 0, "direction": "",
                "observation_count": 0, "observation_sum_ticks": 0,
                "signed_bias_num": 0, "signed_bias_den": 0}

    observations = packet["observations"]
    estimators = packet["estimators"]

    seen_obs = set()
    for obs_id, ticks in observations:
        if obs_id <= 0 or obs_id in seen_obs:
            return early("invalid")
        seen_obs.add(obs_id)

    seen_est = set()
    for est_id, rule in estimators:
        if est_id <= 0 or est_id in seen_est:
            return early("invalid")
        seen_est.add(est_id)

    min_n = packet["min_n"]
    if min_n <= 0:
        return early("invalid")

    leg = packet["leg"]
    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        return early("unknown_leg")

    bias = packet["bias_direction"]
    if bias not in ("upward", "downward", "none"):
        return early("unknown_bias")

    n = len(observations)
    if n < min_n:
        return early("insufficient_sample")

    for est_id, rule in estimators:
        if rule not in VALID_RULES:
            return early("unknown_estimator")

    values = [ticks for _, ticks in observations]
    total = sum(values)
    ordered = sorted(values)
    low = ordered[0]
    high = ordered[-1]

    def estimate(rule):
        if rule == "min":
            return low
        if rule == "max":
            return high
        if rule == "mean_floor":
            return total // n
        if rule == "mean_ceil":
            return -((-total) // n)
        if rule == "median_low":
            return ordered[(n - 1) // 2]
        if rule == "median_high":
            return ordered[n // 2]
        if rule == "midrange_floor":
            return (low + high) // 2
        return -((-(low + high)) // 2)

    def direction_of(est_id, rule):
        value = estimate(rule)
        signed = n * value - total
        if signed > 0:
            return "upward", value, signed
        if signed < 0:
            return "downward", value, signed
        return "none", value, signed

    admissible = []
    for est_id, rule in estimators:
        d, value, signed = direction_of(est_id, rule)
        if d == bias:
            admissible.append((est_id, rule, value, d, signed))

    if not admissible:
        if not estimators:
            return early("no_admissible_estimator")
        est_id, rule = min(estimators, key=lambda row: row[0])
        d, value, signed = direction_of(est_id, rule)
        admissible.append((est_id, rule, value, d, signed))

    admissible.sort(key=lambda row: row[0])
    chosen_id, chosen_rule, chosen_value, chosen_direction, chosen_signed = admissible[0]
    return {"status": "ok",
            "admissible_ids": [row[0] for row in admissible],
            "chosen_id": chosen_id,
            "chosen_rule": chosen_rule,
            "estimate_ticks": chosen_value,
            "estimate_cents": chosen_value * tick_cents,
            "direction": chosen_direction,
            "observation_count": n,
            "observation_sum_ticks": total,
            "signed_bias_num": chosen_signed,
            "signed_bias_den": n}
