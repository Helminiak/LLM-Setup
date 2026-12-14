"""Value the piecewise-linear queue curves at their breakpoints."""

_FIELDS = ("fill_contracts", "gross_cents", "cost_cents", "net_cents")


def _valuation(weighted_fills, gross_per_fill):
    filled = sum(weighted_fills)
    gross = sum(count * value for count, value in zip(weighted_fills, gross_per_fill))
    cost = 1250 * filled
    return (filled, gross, cost, gross - cost)


def queue_economics(data):
    scenarios = data["scenarios"]
    last = None
    last_key = (-1, -1)
    for snapshot in data["snapshots"]:
        key = (snapshot["event_time_ns"], snapshot["recv_time_ns"])
        if last_key < key and max(key) <= data["decision_time_ns"]:
            last, last_key = snapshot, key

    result = dict(action="abstain", reason="missing_snapshot",
                  total_weight=sum(s["weight"] for s in scenarios),
                  keep=None, improve=None)
    if last is None:
        return result

    bid, ask = last["bid_ticks"], last["ask_ticks"]
    buy = data["side"] == "bid"
    qty = data["qty"]
    gross_values = [
        1250 * (s["mark_ticks"] - bid if buy else ask - s["mark_ticks"])
        for s in scenarios
    ]
    best_other = (0, "withdraw")
    if ask > bid + 1:
        fills = [min(qty, s["improve_take"]) * s["weight"] for s in scenarios]
        improved = _valuation(fills, [gross - 1250 for gross in gross_values])
        result["improve"] = {field: [value, value] for field, value in zip(_FIELDS, improved)}
        if improved[-1] > 0:
            best_other = (improved[-1], "improve")
    if last["ahead"] is None:
        return dict(result, reason="unknown_queue")

    lo, hi = last["ahead"]
    knots = {lo, hi}
    queue_curves = []
    for scenario in scenarios:
        take = scenario["keep_take"]
        plateau = min(qty, take)
        zero_fill = scenario["cancel_ahead"] + take
        end_of_plateau = zero_fill - plateau
        knots.update(point for point in (end_of_plateau, zero_fill) if lo <= point <= hi)
        queue_curves.append((scenario["weight"], plateau, zero_fill))

    rows = []
    for ahead in knots:
        fills = [weight * max(0, min(cap, limit - ahead)) for weight, cap, limit in queue_curves]
        rows.append(_valuation(fills, gross_values))
    result["keep"] = {
        field: [min(column), max(column)] for field, column in zip(_FIELDS, zip(*rows))
    }

    # Only keep varies with depth. Between knots its net is linear and the
    # other actions are constant, so the net extrema settle robust ranking.
    low_net, high_net = result["keep"]["net_cents"]
    competitor_net, competitor = best_other
    keep_threshold = max(1, competitor_net)
    if low_net >= keep_threshold:
        return dict(result, action="keep", reason="robust_choice")
    if high_net < keep_threshold:
        return dict(result, action=competitor, reason="robust_choice")
    return dict(result, reason="queue_sensitive")
