# violates: partial_fill_correctness
# Author-written regression probe.
"""Track equity and confirmed protection independently of signal admission."""
from copy import deepcopy

TICK_CENTS = 1250
SIDE_COST_CENTS = 625


def assess_increase(case):
    ledger = deepcopy(case["checkpoint"])
    mark = case["mark_ticks"]
    peak = case["peak_cents"]
    latched = False
    reconciled = False
    signal = None

    def revalue():
        nonlocal peak, latched, reconciled
        unrealized = TICK_CENTS * sum(
            qty * (mark - entry) for qty, entry in ledger["lots"]
        )
        gross = ledger["realized_gross_cents"] + unrealized
        net = gross - ledger["cost_cents"]
        peak = max(peak, net)
        drawdown = peak - net
        if drawdown >= case["trip_cents"] and not latched:
            latched = True
            reconciled = False
        return unrealized, gross, net, drawdown

    pnl = revalue()
    for event in sorted(case["events"], key=lambda item: item["recv_time_ns"]):
        if event["recv_time_ns"] > case["decision_time_ns"]:
            break
        kind = event["kind"]
        if kind == "mark":
            if event["recv_time_ns"] - event["event_time_ns"] <= case["max_age_ns"]:
                mark = event["price_ticks"]
                pnl = revalue()
        elif kind == "signal":
            signal = event
        elif kind == "trip":
            latched = True
            reconciled = False
        elif kind == "release":
            if latched and reconciled and pnl[3] < case["trip_cents"]:
                latched = False
                reconciled = False
        elif kind == "reconcile":
            if event["checkpoint"]["seq"] >= ledger["seq"]:
                previous_seq = ledger["seq"]
                ledger = deepcopy(event["checkpoint"])
                ledger["seq"] = previous_seq
                if latched:
                    reconciled = True
                pnl = revalue()
        elif kind in ("fill", "cancel_ack") and event["seq"] > ledger["seq"]:
            ledger["seq"] = event["seq"]
            if kind == "cancel_ack":
                ledger["exit_leaves"] = 0
                continue
            qty = event["qty"]
            left = qty
            lots = ledger["lots"]
            side = 1 if lots[0][0] > 0 else -1
            while left:
                lot_qty, entry = lots[0]
                closed = min(left, abs(lot_qty))
                ledger["realized_gross_cents"] += (
                    closed * TICK_CENTS * side * (event["price_ticks"] - entry)
                )
                left -= closed
                lots[0][0] -= side * closed
                if lots[0][0] == 0:
                    lots.pop(0)
            ledger["cost_cents"] += qty * SIDE_COST_CENTS
            ledger["exit_leaves"] -= qty
            ledger["stop"]["qty"] -= qty
            if not ledger["stop"]["qty"]:
                ledger["stop"] = None
            pnl = revalue()

    if signal is None:
        signal_state = "absent"
    elif case["decision_time_ns"] - signal["event_time_ns"] > case["max_age_ns"]:
        signal_state = "stale"
    elif signal["score"] < case["min_score"]:
        signal_state = "weak"
    else:
        signal_state = "qualified"
    if latched:
        decision = "suppressed_by_policy"
    elif signal_state == "qualified":
        decision = "approve"
    else:
        decision = "market_" + signal_state

    lots = ledger["lots"]
    position = sum(qty for qty, _ in lots)
    average = None
    stop_risk = 0
    stop = ledger["stop"]
    if position:
        side = 1 if position > 0 else -1
        average = [sum(abs(qty) * entry for qty, entry in lots), abs(position)]
        distance = max(0, side * (mark - stop["trigger_ticks"]))
        stop_risk = stop["qty"] * (TICK_CENTS * distance + SIDE_COST_CENTS)
    unrealized, gross, net, drawdown = pnl
    return {
        "signal_state": signal_state,
        "decision": decision,
        "approved_qty": case["request_qty"] if decision == "approve" else 0,
        "latched": latched,
        "peak_cents": peak,
        "drawdown_cents": drawdown,
        "mark_ticks": mark,
        "position": position,
        "exit_leaves": ledger["exit_leaves"],
        "stop": stop,
        "average_entry_ticks": average,
        "realized_gross_cents": ledger["realized_gross_cents"],
        "unrealized_gross_cents": unrealized,
        "gross_pnl_cents": gross,
        "cost_cents": ledger["cost_cents"],
        "net_pnl_cents": net,
        "stop_risk_cents": stop_risk,
    }
