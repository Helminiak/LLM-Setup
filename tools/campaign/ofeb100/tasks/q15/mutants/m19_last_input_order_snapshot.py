# violates: greatest_sequence_snapshot_wins
# Selects the last eligible snapshot in event input-list order instead of the greatest sequence.
"""Integer oracle for the synthetic protective pair management contract."""


def reconstruct(data):
    decision = data["decision_time_ns"]
    session = next(
        (s for s in data["sessions"] if s["open_ns"] <= decision < s["close_ns"]),
        None,
    )
    if session is None:
        return None, "session_closed"

    snapshots = {}
    deltas = {}
    for event in data["events"]:
        if event["session"] != session["id"]:
            continue
        if not session["open_ns"] <= event["event_time_ns"] <= decision:
            continue
        if event["recv_time_ns"] > decision:
            continue
        book = snapshots if event["kind"] == "snapshot" else deltas
        book[event["seq"]] = event["groups"]

    if not snapshots:
        return None, "missing_snapshot"
    eligible_snapshots = [e for e in data["events"]
                          if e["kind"] == "snapshot" and e["session"] == session["id"]
                          and session["open_ns"] <= e["event_time_ns"] <= decision
                          and e["recv_time_ns"] <= decision]
    watermark = eligible_snapshots[-1]["seq"]
    state = dict(snapshots[watermark])
    next_seq = watermark + 1
    for seq in sorted(seq for seq in deltas if seq > watermark):
        if seq != next_seq:
            return None, "sequence_gap"
        state.update(deltas[seq])
        next_seq += 1
    return state, None


def result(action, reason):
    return {
        "action": action,
        "reason": reason,
        "amend_qty": 0,
        "stop_ticks": None,
        "target_ticks": None,
        "realized_gross_cents": None,
        "realized_net_cents": None,
        "unrealized_gross_cents": None,
        "unrealized_net_cents": None,
        "gross_pnl_cents": None,
        "net_pnl_cents": None,
        "remaining_risk_cents": None,
    }


def reconciled(position, protection, qty, direction):
    if position["qty"] == 0:
        return (protection["exit_side"] == protection["stop_qty"] == protection["target_qty"] == 0
                and protection["stop_ticks"] is None and protection["target_ticks"] is None)
    return (protection["exit_side"] == -direction
            and protection["stop_qty"] == qty and protection["target_qty"] == qty
            and protection["stop_ticks"] is not None and protection["target_ticks"] is not None)


def stress_risk(stop, qty, adverse_ticks, side_cost):
    return qty * max(0, 1250 * (adverse_ticks - stop) + 2 * side_cost)


def manage(data):
    state, error = reconstruct(data)
    if error is not None:
        return result("block", error)

    limits = data["limits"]
    if any(group is None for group in state.values()):
        return result("block", "missing_state")
    decision_time = data["decision_time_ns"]
    if any(decision_time - group["observed_ns"] > limits["max_age_ns"]
           for group in state.values()):
        return result("block", "stale_state")

    position = state["position"]
    protection = state["protection"]
    market = state["market"]
    qty = abs(position["qty"])
    direction = 1 if position["qty"] > 0 else -1
    entry = position["entry_ticks"]
    quote = market["bid_ticks"] if direction == 1 else market["ask_ticks"]
    mark = direction * (quote - entry) if qty else 0
    side_cost = (limits["commission_cents_per_contract_side"]
                 + limits["fee_cents_per_contract_side"])
    realized_gross = position["realized_gross_cents"]
    realized_net = realized_gross - position["realized_costs_cents"]
    unrealized_gross = qty * mark * 1250
    unrealized_net = unrealized_gross - 2 * qty * side_cost

    outcome = result("block", "protection_mismatch")
    outcome.update(
        realized_gross_cents=realized_gross,
        realized_net_cents=realized_net,
        unrealized_gross_cents=unrealized_gross,
        unrealized_net_cents=unrealized_net,
        gross_pnl_cents=realized_gross + unrealized_gross,
        net_pnl_cents=realized_net + unrealized_net,
    )
    if not reconciled(position, protection, qty, direction):
        return outcome
    if not qty:
        outcome.update(action="hold", reason="flat", remaining_risk_cents=0)
        return outcome

    stop = direction * (protection["stop_ticks"] - entry)
    target = direction * (protection["target_ticks"] - entry)
    adverse_ticks = limits["stop_slip_ticks"] + limits["gap_ticks"]
    outcome["remaining_risk_cents"] = stress_risk(stop, qty, adverse_ticks, side_cost)
    if mark <= stop or mark >= target:
        outcome["reason"] = "exit_touched"
        return outcome

    volatility = market["volatility_ticks"]
    new_stop = max(stop, mark - 2 * volatility)
    if mark >= 6:
        new_stop = max(new_stop, 0)
    budget = limits["risk_budget_cents"]
    if stress_risk(new_stop, qty, adverse_ticks, side_cost) > budget:
        minimum_stop = adverse_ticks - (budget // qty - 2 * side_cost) // 1250
        new_stop = max(new_stop, minimum_stop)
    if new_stop > mark - 1:
        outcome["reason"] = "risk_budget"
        return outcome

    new_target = min(target, mark + 2 * volatility)
    if new_stop == stop and new_target == target:
        outcome.update(action="hold", reason="unchanged")
        return outcome

    outcome.update(
        action="amend_pair",
        reason="adjusted",
        amend_qty=qty,
        stop_ticks=entry + direction * new_stop,
        target_ticks=entry + direction * new_target,
        remaining_risk_cents=stress_risk(new_stop, qty, adverse_ticks, side_cost),
    )
    return outcome
