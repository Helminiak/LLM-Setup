"""Alternative implementation of the entry qualification specification."""


def qualify(data):
    response = dict(decision="no_entry", reason="session_closed",
                    entry_ticks=None, stop_ticks=None, qty=0, risk_cents=0)
    now = data["decision_time_ns"]
    sessions = [s for s in data["sessions"] if s["open_ns"] <= now < s["close_ns"]]
    if not sessions:
        return response
    session = sessions[0]
    eligible = [
        e for e in data["events"]
        if e["session"] == session["id"]
        and session["open_ns"] <= e["event_time_ns"] <= now
        and e["recv_time_ns"] <= now
    ]
    snapshots = [e for e in eligible if e["kind"] == "snapshot"]
    response.update(decision="abstain", reason="missing_snapshot")
    if not snapshots:
        return response
    base = max(snapshots, key=lambda e: e["seq"])
    updates = {e["seq"]: e["groups"] for e in eligible
               if e["kind"] == "delta" and e["seq"] > base["seq"]}
    if updates and len(updates) != max(updates) - base["seq"]:
        response["reason"] = "sequence_gap"
        return response
    groups = base["groups"].copy()
    for sequence in sorted(updates):
        groups.update(updates[sequence])
    if None in groups.values():
        response["reason"] = "missing_state"
        return response
    limits = data["limits"]
    if min(g["observed_ns"] for g in groups.values()) < now - limits["max_age_ns"]:
        response["reason"] = "stale_state"
        return response

    account = groups["account"]
    market = groups["market"]
    bid, ask = market["bid_ticks"], market["ask_ticks"]
    response["decision"] = "no_entry"
    if account["position_qty"] or account["working_entry_qty"]:
        response["reason"] = "not_flat"
        return response
    if ask - bid > 3:
        response["reason"] = "wide_spread"
        return response

    flow = groups["flow"]
    net = flow["buy_qty"] - flow["sell_qty"]
    uncertainty = flow["unknown_qty"]
    trend = groups["trend"]["trend_ticks"]
    if abs(net) - uncertainty < 4 <= abs(net) + uncertainty:
        response.update(decision="abstain", reason="ambiguous_flow")
        return response
    if abs(trend) < 3 or abs(net) + uncertainty < 4:
        response["reason"] = "no_confirmation"
        return response
    if (trend > 0) != (net > 0):
        response["reason"] = "conflicting_evidence"
        return response

    distance = max(3, market["volatility_ticks"])
    tick_risk = distance + limits["entry_slip_ticks"] + limits["stop_slip_ticks"]
    round_trip_cost = 2 * (limits["commission_cents_per_contract_side"]
                           + limits["fee_cents_per_contract_side"])
    per_contract = tick_risk * 1250 + round_trip_cost
    funds = limits["risk_limit_cents"] - account["used_risk_cents"]
    qty = min(funds // per_contract, limits["max_entry_qty"])
    if qty <= 0:
        response["reason"] = "risk_budget"
        return response
    if trend > 0:
        return dict(decision="enter_long", reason="qualified", entry_ticks=ask,
                    stop_ticks=ask - distance, qty=qty, risk_cents=qty * per_contract)
    return dict(decision="enter_short", reason="qualified", entry_ticks=bid,
                stop_ticks=bid + distance, qty=qty, risk_cents=qty * per_contract)
