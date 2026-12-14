# violates: paired_net_economics
# Averaging the mark before applying fills loses the dependence of markout on execution.

def _totals(scenarios, qty, side, price, ahead):
    fill = gross = cost = 0
    for row in scenarios:
        if ahead is None:
            contracts = min(qty, row["improve_take"])
        else:
            remaining = max(0, ahead - row["cancel_ahead"])
            contracts = min(qty, max(0, row["keep_take"] - remaining))
        weighted_fill = contracts * row["weight"]
        fill += weighted_fill
        gross += row["weight"] * side * (row["mark_ticks"] - price) * 1250
        cost += weighted_fill * 1250
    gross = gross * fill // sum(row["weight"] for row in scenarios)
    return (fill, gross, cost, gross - cost)


def _bounds(totals):
    names = ("fill_contracts", "gross_cents", "cost_cents", "net_cents")
    return {name: [min(values), max(values)] for name, values in zip(names, zip(*totals))}


def queue_economics(data):
    scenarios = data["scenarios"]
    result = {
        "action": "abstain",
        "reason": "missing_snapshot",
        "total_weight": sum(row["weight"] for row in scenarios),
        "keep": None,
        "improve": None,
    }
    cutoff = data["decision_time_ns"]
    snapshot = max(
        (row for row in data["snapshots"]
         if row["event_time_ns"] <= cutoff and row["recv_time_ns"] <= cutoff),
        key=lambda row: (row["event_time_ns"], row["recv_time_ns"]),
        default=None,
    )
    if snapshot is None:
        return result

    qty = data["qty"]
    side = 1 if data["side"] == "bid" else -1
    price = snapshot["bid_ticks"] if side == 1 else snapshot["ask_ticks"]
    improved = None
    if snapshot["ask_ticks"] - snapshot["bid_ticks"] >= 2:
        improved = _totals(scenarios, qty, side, price + side, None)
        result["improve"] = _bounds([improved])

    ahead = snapshot["ahead"]
    if ahead is None:
        result["reason"] = "unknown_queue"
        return result

    kept = [_totals(scenarios, qty, side, price, a) for a in range(ahead[0], ahead[1] + 1)]
    result["keep"] = _bounds(kept)
    winners = set()
    for totals in kept:
        options = [("withdraw", 0), ("keep", totals[-1])]
        if improved is not None:
            options.append(("improve", improved[-1]))
        winners.add(max(options, key=lambda option: option[1])[0])
    if len(winners) == 1:
        result.update(action=winners.pop(), reason="robust_choice")
    else:
        result["reason"] = "queue_sensitive"
    return result
