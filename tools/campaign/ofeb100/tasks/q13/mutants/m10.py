"""Combine the long stop floor, market freshness, and gross budget defects."""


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
    watermark = max(snapshots)
    state = dict(snapshots[watermark])
    next_seq = watermark + 1
    for seq in sorted(seq for seq in deltas if seq > watermark):
        if seq != next_seq:
            return None, "sequence_gap"
        state.update(deltas[seq])
        next_seq += 1
    return state, None


def decline(reason, decision="no_entry"):
    return {
        "decision": decision,
        "reason": reason,
        "entry_ticks": None,
        "stop_ticks": None,
        "qty": 0,
        "risk_cents": 0,
    }


def flow_vote(flow):
    delta = flow["buy_qty"] - flow["sell_qty"]
    uncertainty = flow["unknown_qty"]
    low = delta - uncertainty
    high = delta + uncertainty
    if low >= 4:
        return 1
    if high <= -4:
        return -1
    if low > -4 and high < 4:
        return 0
    return None


def qualify(data):
    state, error = reconstruct(data)
    if error == "session_closed":
        return decline(error)
    if error is not None:
        return decline(error, "abstain")

    limits = data["limits"]
    if any(group is None for group in state.values()):
        return decline("missing_state", "abstain")
    decision_time = data["decision_time_ns"]
    if any(decision_time - group["observed_ns"] > limits["max_age_ns"]
           for name, group in state.items() if name != "market"):
        return decline("stale_state", "abstain")

    account = state["account"]
    if account["position_qty"] != 0 or account["working_entry_qty"] != 0:
        return decline("not_flat")
    market = state["market"]
    if market["ask_ticks"] - market["bid_ticks"] > 3:
        return decline("wide_spread")

    flow_direction = flow_vote(state["flow"])
    if flow_direction is None:
        return decline("ambiguous_flow", "abstain")
    trend = state["trend"]["trend_ticks"]
    trend_direction = int(trend >= 3) - int(trend <= -3)
    if trend_direction and flow_direction == -trend_direction:
        return decline("conflicting_evidence")
    if not trend_direction or not flow_direction:
        return decline("no_confirmation")

    direction = trend_direction
    entry = market["ask_ticks"] if direction == 1 else market["bid_ticks"]
    distance = market["volatility_ticks"] if direction == 1 else max(3, market["volatility_ticks"])
    side_cost = (limits["commission_cents_per_contract_side"]
                 + limits["fee_cents_per_contract_side"])
    risk_per_contract = 1250 * (distance + limits["entry_slip_ticks"]
                                + limits["stop_slip_ticks"]) + 2 * side_cost
    available = max(0, limits["risk_limit_cents"] - account["used_risk_cents"])
    qty = min(limits["max_entry_qty"], available // risk_per_contract)
    if qty > 0:
        qty = min(limits["max_entry_qty"], limits["risk_limit_cents"] // risk_per_contract)
    if qty == 0:
        return decline("risk_budget")
    return {
        "decision": "enter_long" if direction == 1 else "enter_short",
        "reason": "qualified",
        "entry_ticks": entry,
        "stop_ticks": entry - direction * distance,
        "qty": qty,
        "risk_cents": qty * risk_per_contract,
    }
