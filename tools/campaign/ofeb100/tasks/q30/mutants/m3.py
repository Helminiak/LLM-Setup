# violates: emergency_inhibition
"""Standalone candidate with one targeted defect."""

from collections import deque
from math import gcd


def split_records(data):
    decision = data["decision_time_ns"]
    market_key = None
    mark = None
    journal = {}
    for index, row in enumerate(data["records"]):
        kind = row["kind"]
        if kind == "market":
            received = row["recv_time_ns"]
            age = decision - row["event_time_ns"]
            key = (row["event_time_ns"], received, index)
            if received <= decision and 0 <= age <= data["market_max_age_ns"]:
                if market_key is None or key > market_key:
                    market_key = key
                    mark = row["price_ticks"]
        elif row["recv_time_ns"] <= decision:
            if kind in ("halt", "release") and decision - row["event_time_ns"] > data["market_max_age_ns"]:
                continue
            journal.setdefault(row["seq"], row)
    return mark, [journal[seq] for seq in sorted(journal)]


def accounting(fills, mark, fee):
    lots = deque()
    realized = 0
    costs = 0
    for fill in fills:
        side, qty, price = fill["side"], fill["qty"], fill["price_ticks"]
        costs += qty * fee
        while qty and lots and lots[0][0] != side:
            lot_side, lot_qty, entry = lots.popleft()
            matched = min(qty, lot_qty)
            realized += lot_side * matched * (price - entry) * 1250
            qty -= matched
            if matched < lot_qty:
                lots.appendleft((lot_side, lot_qty - matched, entry))
        if qty:
            lots.append((side, qty, price))

    position = sum(side * qty for side, qty, _ in lots)
    entry = None
    unrealized = 0
    if position:
        basis = sum(qty * price for _, qty, price in lots)
        divisor = gcd(basis, abs(position))
        entry = [basis // divisor, abs(position) // divisor]
        unrealized = None if mark is None else (position * mark - lots[0][0] * basis) * 1250
    return {
        "position_qty": position,
        "avg_entry_ticks": entry,
        "gross_realized_cents": realized,
        "gross_unrealized_cents": unrealized,
        "costs_cents": costs,
        "net_pnl_cents": None if unrealized is None else realized + unrealized - costs,
    }


def contain(data):
    mark, journal = split_records(data)
    fills = []
    working = set(data["preexisting_entry_ids"])
    halted = False
    for row in journal:
        kind = row["kind"]
        if kind == "fill":
            fills.append(row)
            if row["leaves"] == 0:
                working.discard(row["id"])
        elif kind == "cancel_ack":
            working.discard(row["id"])
        else:
            halted = kind == "halt"

    if halted:
        status = "halted"
    elif not data["gate_up"]:
        status = "gate_unavailable"
    elif mark is None:
        status = "market_unknown"
    else:
        status = "ready"

    request = data["request_qty"]
    route_qty = request if status == "ready" and request <= data["permit_qty"] else 0
    ledger = accounting(fills, mark, data["fee_cents"])
    position = ledger["position_qty"]
    stop = data["stop"]
    covered = min(abs(position), stop["leaves"]) if stop is not None else 0
    uncovered = abs(position) - covered
    stress_loss = 0
    if position:
        if uncovered or mark is None:
            stress_loss = None
        else:
            side = 1 if position > 0 else -1
            stressed_exit = stop["stop_ticks"] - side
            adverse_ticks = max(0, side * (mark - stressed_exit))
            stress_loss = covered * (1250 * adverse_ticks + data["fee_cents"])

    return {
        "status": status,
        "route_entry_qty": route_qty,
        "working_entry_ids": sorted(working),
        "cancel_entry_ids": [] if status == "ready" else sorted(working),
        "preserve_stop": stop,
        "covered_qty": covered,
        "uncovered_qty": uncovered,
        "stop_stress_loss_cents": stress_loss,
        "accounting": ledger,
    }
