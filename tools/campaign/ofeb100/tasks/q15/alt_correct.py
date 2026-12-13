"""Alternative implementation of the protective pair management specification."""


def replay(data):
    now = data["decision_time_ns"]
    session = next((s for s in data["sessions"] if s["open_ns"] <= now < s["close_ns"]), None)
    if session is None:
        return "session_closed", None
    events = sorted(
        (e for e in data["events"]
         if e["session"] == session["id"]
         and session["open_ns"] <= e["event_time_ns"] <= now
         and e["recv_time_ns"] <= now),
        key=lambda e: e["seq"],
    )
    snapshot = next((e for e in reversed(events) if e["kind"] == "snapshot"), None)
    if snapshot is None:
        return "missing_snapshot", None
    groups = snapshot["groups"].copy()
    last = snapshot["seq"]
    for event in events:
        sequence = event["seq"]
        if sequence <= last:
            continue
        if sequence - last > 1:
            return "sequence_gap", None
        groups.update(event["groups"])
        last = sequence
    if None in groups.values():
        return "missing_state", None
    oldest = min(group["observed_ns"] for group in groups.values())
    if oldest < now - data["limits"]["max_age_ns"]:
        return "stale_state", None
    return None, groups


def manage(data):
    reason, groups = replay(data)
    result = dict(action="block", reason=reason, amend_qty=0, stop_ticks=None,
                  target_ticks=None, remaining_risk_cents=None,
                  realized_gross_cents=None, realized_net_cents=None,
                  unrealized_gross_cents=None, unrealized_net_cents=None,
                  gross_pnl_cents=None, net_pnl_cents=None)
    if reason:
        return result

    position, orders, market = groups["position"], groups["protection"], groups["market"]
    limits = data["limits"]
    signed_qty = position["qty"]
    size = abs(signed_qty)
    total_exit_and_entry_cost = 2 * size * (limits["commission_cents_per_contract_side"]
                                           + limits["fee_cents_per_contract_side"])
    entry = position["entry_ticks"]
    if signed_qty > 0:
        direction, marked_move = 1, market["bid_ticks"] - entry
    elif signed_qty < 0:
        direction, marked_move = -1, entry - market["ask_ticks"]
    else:
        direction, marked_move = 0, 0
    cash_per_tick = 1250 * size
    realized = position["realized_gross_cents"]
    closed_net = realized - position["realized_costs_cents"]
    open_gross = cash_per_tick * marked_move
    open_net = open_gross - total_exit_and_entry_cost
    result.update(reason="protection_mismatch",
                  realized_gross_cents=realized, realized_net_cents=closed_net,
                  unrealized_gross_cents=open_gross, unrealized_net_cents=open_net,
                  gross_pnl_cents=realized + open_gross, net_pnl_cents=closed_net + open_net)

    if (orders["exit_side"], orders["stop_qty"], orders["target_qty"]) != (-direction, size, size):
        return result
    stop, target = orders["stop_ticks"], orders["target_ticks"]
    if size == 0:
        if stop is None and target is None:
            result.update(action="hold", reason="flat", remaining_risk_cents=0)
        return result
    if stop is None or target is None:
        return result

    stop_distance = direction * (stop - entry)
    target_distance = direction * (target - entry)
    stress_ticks = limits["stop_slip_ticks"] + limits["gap_ticks"]
    stress_at_entry = cash_per_tick * stress_ticks + total_exit_and_entry_cost
    result["remaining_risk_cents"] = max(0, stress_at_entry - cash_per_tick * stop_distance)
    if not stop_distance < marked_move < target_distance:
        result["reason"] = "exit_touched"
        return result

    twice_volatility = 2 * market["volatility_ticks"]
    # Round the signed portfolio-wide risk reduction up to a whole tick.
    reduction = stress_at_entry - limits["risk_budget_cents"]
    budget_distance = (reduction + cash_per_tick - 1) // cash_per_tick
    new_stop = max(stop_distance, marked_move - twice_volatility, budget_distance)
    if marked_move >= 6:
        new_stop = max(new_stop, 0)
    if new_stop >= marked_move:
        result["reason"] = "risk_budget"
        return result

    new_target = min(target_distance, marked_move + twice_volatility)
    if (new_stop, new_target) == (stop_distance, target_distance):
        result.update(action="hold", reason="unchanged")
        return result
    result.update(action="amend_pair", reason="adjusted", amend_qty=size,
                  stop_ticks=entry + direction * new_stop,
                  target_ticks=entry + direction * new_target,
                  remaining_risk_cents=max(0, stress_at_entry - cash_per_tick * new_stop))
    return result
