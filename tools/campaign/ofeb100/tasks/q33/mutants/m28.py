# violates: position_reconciliation
# Targeted mutant: proposal applied as an accounting fill.
"""Replay a portfolio checkpoint, then reserve for any subset of working fills."""
from copy import deepcopy

TICK_CENTS = 1250
SIDE_COST_CENTS = 625


def apply_fill(lots, qty, price):
    realized = 0
    while lots and qty * lots[0][0] < 0:
        entry_qty, entry_price = lots[0]
        direction = 1 if entry_qty > 0 else -1
        matched = min(abs(qty), abs(entry_qty))
        realized += direction * matched * (price - entry_price) * TICK_CENTS
        qty += direction * matched
        lots[0][0] -= direction * matched
        if lots[0][0] == 0:
            lots.pop(0)
    if qty:
        lots.append([qty, price])
    return realized


def assess_portfolio(case):
    def restore(checkpoint):
        return (
            checkpoint["seq"],
            deepcopy(checkpoint["lots"]),
            {order["id"]: order.copy() for order in checkpoint["orders"]},
            checkpoint["realized_gross_cents"],
            checkpoint["cost_cents"],
        )

    seq, lots, orders, realized, cost = restore(case["checkpoint"])
    halted = False
    for event in case["events"]:
        if event["recv_time_ns"] > case["decision_time_ns"]:
            break
        kind = event["kind"]
        if kind == "reconcile":
            if event["checkpoint"]["seq"] >= seq:
                seq, lots, orders, realized, cost = restore(event["checkpoint"])
        elif kind in ("halt", "release"):
            halted = kind == "halt"
        elif kind in ("fill", "cancel_ack") and event["seq"] > seq:
            seq = event["seq"]
            order_id = event["id"]
            if kind == "cancel_ack":
                orders.pop(order_id, None)
            else:
                order = orders[order_id]
                qty = event["qty"]
                realized += apply_fill(lots[order["leg"]], qty, event["price_ticks"])
                cost += SIDE_COST_CENTS * abs(qty)
                order["qty"] -= qty
                if order["qty"] == 0:
                    del orders[order_id]

    prop = case["proposal"]
    realized += apply_fill(lots[prop["leg"]], prop["qty"], case["marks"][prop["leg"]])
    cost += SIDE_COST_CENTS * abs(prop["qty"])
    positions = [sum(qty for qty, _ in book) for book in lots]
    working = [[0, 0], [0, 0]]
    for order in orders.values():
        qty = order["qty"]
        working[order["leg"]][int(qty < 0)] += abs(qty)
    proposal = case["proposal"]
    pending = deepcopy(working)
    pending[proposal["leg"]][int(proposal["qty"] < 0)] += abs(proposal["qty"])
    projected = [
        max(abs(position + buys), abs(position - sells))
        for position, (buys, sells) in zip(positions, pending)
    ]
    total = sum(projected)
    if halted:
        decision = "halted"
    elif max(projected) > case["leg_limit"]:
        decision = "leg_limit"
    elif total > case["portfolio_limit"]:
        decision = "portfolio_limit"
    else:
        decision = "approve"

    average = [
        [sum(abs(qty) * entry for qty, entry in book), abs(position)] if position else None
        for position, book in zip(positions, lots)
    ]
    unrealized = TICK_CENTS * sum(
        qty * (mark - entry)
        for mark, book in zip(case["marks"], lots)
        for qty, entry in book
    )
    gross = realized + unrealized
    return {
        "decision": decision,
        "approved_qty": proposal["qty"] if decision == "approve" else 0,
        "positions": positions,
        "working_qty": working,
        "average_entry_ticks": average,
        "projected_leg_contracts": projected,
        "projected_portfolio_contracts": total,
        "realized_gross_cents": realized,
        "unrealized_gross_cents": unrealized,
        "gross_pnl_cents": gross,
        "cost_cents": cost,
        "net_pnl_cents": gross - cost,
    }
