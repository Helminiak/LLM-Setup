"""Re-select on the held-out panel when attributing the frozen model's outcomes."""


def score_order(order, session_close, cutoff, side_cost, exit_slip):
    decision = order["decision_time_ns"]
    expiry = order["expires_ns"]
    feature = order["feature"]
    if max(feature["event_time_ns"], feature["recv_time_ns"]) > decision:
        return 0, 0, 0, 1, 0

    side = order["side"]
    limit = order["limit_ticks"]
    prints = {}
    for trade in order["prints"]:
        if (
            decision < trade["event_time_ns"] <= expiry
            and trade["recv_time_ns"] <= expiry
            and trade["aggressor"] == -side
            and side * (limit - trade["price_ticks"]) > 0
        ):
            prints[trade["id"]] = trade["qty"]
    qty = min(order["qty"], sum(prints.values()))
    if not qty:
        return 0, 0, 0, 0, 1

    quote = order["exit_quote"]
    if (
        quote is None
        or not expiry <= quote["event_time_ns"] < session_close
        or quote["recv_time_ns"] > cutoff
    ):
        return None
    mark = quote["bid_ticks"] if side == 1 else quote["ask_ticks"]
    gross = qty * 1250 * (side * (mark - limit) - exit_slip)
    return gross, gross - 2 * qty * side_cost, qty, 0, 0


def score_panel(data, events, phase, cutoff):
    rows = {
        (event["strategy"], event["session"]): event["orders"]
        for event in events
        if max(event["event_time_ns"], event["recv_time_ns"]) <= cutoff
    }
    side_cost = (
        data["commission_cents_per_contract_side"]
        + data["fee_cents_per_contract_side"]
    )
    scores = {}
    for strategy in data["strategies"]:
        totals = [0] * 5
        for session in data["sessions"]:
            if session["phase"] != phase:
                continue
            orders = rows.get((strategy, session["id"]))
            if orders is None:
                return None
            for order in orders:
                result = score_order(
                    order, session["close_ns"], cutoff, side_cost, data["exit_slip_ticks"]
                )
                if result is None:
                    return None
                totals = [old + increment for old, increment in zip(totals, result)]
        scores[strategy] = totals
    return scores


def winner(scores):
    return min(scores, key=lambda strategy: (-scores[strategy][1], strategy))


def audit(data):
    outcome = dict.fromkeys(
        (
            "selected_strategy", "training_net_cents", "test_winner",
            "test_winner_net_cents", "selection_uplift_cents",
            "test_realized_gross_cents", "test_realized_net_cents",
            "test_unrealized_gross_cents", "test_unrealized_net_cents",
            "test_remaining_risk_cents", "test_filled_qty", "test_leaked_orders",
            "test_unfilled_orders",
        )
    )
    decision = data["decision_time_ns"]
    sealed = data["sealed_seq"]
    observed = {}
    for event in data["events"]:
        if 1 <= event["seq"] <= sealed and max(event["event_time_ns"], event["recv_time_ns"]) <= decision:
            earlier_copy = observed.get(event["seq"])
            if earlier_copy is None or event["recv_time_ns"] < earlier_copy["recv_time_ns"]:
                observed[event["seq"]] = event
    if len(observed) != sealed:
        return dict(outcome, status="sequence_gap")

    events = [observed[seq] for seq in sorted(observed)]
    training = score_panel(data, events, "train", data["freeze_time_ns"])
    if training is None:
        return dict(outcome, status="training_incomplete")
    selected = winner(training)
    outcome.update(selected_strategy=selected, training_net_cents=training[selected][1])

    test = score_panel(data, events, "test", decision)
    if test is None:
        return dict(outcome, status="test_incomplete")
    test_winner = winner(test)
    gross, net, qty, leaked, unfilled = test[test_winner]
    return dict(
        outcome, status="complete", test_winner=test_winner, test_winner_net_cents=test[test_winner][1],
        selection_uplift_cents=test[test_winner][1] - net, test_realized_gross_cents=gross,
        test_realized_net_cents=net, test_unrealized_gross_cents=0, test_unrealized_net_cents=0,
        test_remaining_risk_cents=0, test_filled_qty=qty, test_leaked_orders=leaked,
        test_unfilled_orders=unfilled,
    )
