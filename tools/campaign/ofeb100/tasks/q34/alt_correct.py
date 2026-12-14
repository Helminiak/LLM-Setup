"""Alternative that separates ledger transitions from a drawdown state fold."""
from collections import deque


def replay(case):
    checkpoint = case["checkpoint"]
    state = {**checkpoint, "lots": deque(tuple(lot) for lot in checkpoint["lots"])}
    mark = case["mark_ticks"]
    cutoff = case["decision_time_ns"]
    visible = [event for event in case["events"] if event["recv_time_ns"] <= cutoff]
    yield "equity", state, mark
    for item in sorted(visible, key=lambda event: event["recv_time_ns"]):
        kind = item["kind"]
        if kind in ("trip", "release"):
            yield kind, state, mark
        elif kind == "mark":
            if item["event_time_ns"] >= item["recv_time_ns"] - case["max_age_ns"]:
                mark = item["price_ticks"]
                yield "equity", state, mark
        elif kind == "reconcile":
            checkpoint = item["checkpoint"]
            if checkpoint["seq"] >= state["seq"]:
                state = {**checkpoint, "lots": deque(tuple(lot) for lot in checkpoint["lots"])}
                yield "reconcile", state, mark
        elif kind in ("cancel_ack", "fill") and item["seq"] > state["seq"]:
            state["seq"] = item["seq"]
            if kind == "cancel_ack":
                state["exit_leaves"] = 0
                continue
            closed = item["qty"]
            balance = closed
            while balance:
                amount, entry = state["lots"].popleft()
                side = 1 if amount > 0 else -1
                used = min(abs(amount), balance)
                state["realized_gross_cents"] += (
                    1250 * used * side * (item["price_ticks"] - entry)
                )
                if used < abs(amount):
                    state["lots"].appendleft((amount - side * used, entry))
                balance -= used
            state["exit_leaves"] -= closed
            state["cost_cents"] += 625 * closed
            stop = state["stop"]
            stop_qty = stop["qty"] - closed
            state["stop"] = {**stop, "qty": stop_qty} if stop_qty else None
            yield "equity", state, mark


def assess_increase(case):
    # 0 permits increases, 1 requires reconciliation, 2 permits authorized release.
    mode = 0
    peak = case["peak_cents"]
    for kind, state, mark in replay(case):
        if kind == "trip":
            mode = 1
        elif kind == "release":
            if mode == 2 and peak - net < case["trip_cents"]:
                mode = 0
        else:
            if mode and kind == "reconcile":
                mode = 2
            unrealized = sum(n * (mark - entry) for n, entry in state["lots"]) * 1250
            realized = state["realized_gross_cents"]
            gross = realized + unrealized
            net = gross - state["cost_cents"]
            peak = max(peak, net)
            if not mode and peak - net >= case["trip_cents"]:
                mode = 1

    latest = next(
        (
            item for item in reversed(case["events"])
            if item["kind"] == "signal" and item["recv_time_ns"] <= case["decision_time_ns"]
        ),
        None,
    )
    signal_states = ("absent", "stale", "weak", "qualified")
    if latest is None:
        signal = signal_states[0]
    elif latest["event_time_ns"] < case["decision_time_ns"] - case["max_age_ns"]:
        signal = signal_states[1]
    else:
        signal = signal_states[2 + int(latest["score"] >= case["min_score"])]
    decisions = dict(zip(signal_states, ("market_absent", "market_stale", "market_weak", "approve")))
    decision = "suppressed_by_policy" if mode else decisions[signal]

    position = sum(n for n, _ in state["lots"])
    stop = state["stop"]
    if position:
        side = 1 if position > 0 else -1
        average = [sum(abs(n) * entry for n, entry in state["lots"]), abs(position)]
        risk = stop["qty"] * (625 + 1250 * max(0, side * (mark - stop["trigger_ticks"])))
    else:
        average, risk = None, 0
    return {
        "signal_state": signal,
        "decision": decision,
        "approved_qty": case["request_qty"] * int(decision == "approve"),
        "latched": bool(mode),
        "peak_cents": peak,
        "drawdown_cents": peak - net,
        "mark_ticks": mark,
        "position": position,
        "exit_leaves": state["exit_leaves"],
        "stop": stop,
        "average_entry_ticks": average,
        "realized_gross_cents": realized,
        "unrealized_gross_cents": unrealized,
        "gross_pnl_cents": gross,
        "cost_cents": state["cost_cents"],
        "net_pnl_cents": net,
        "stop_risk_cents": risk,
    }
