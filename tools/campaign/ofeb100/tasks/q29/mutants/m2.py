# violates: no_duplicate_execution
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


def reconcile(data):
    mark, journal = split_records(data)
    snapshot = data["snapshot"]
    verified = snapshot["complete"] == 1 and snapshot["generation"] == data["restart_generation"]
    orders = {row["id"]: dict(row) for row in snapshot["orders"]} if verified else {}
    fills = []
    halted = False
    for row in journal:
        kind = row["kind"]
        if kind == "fill":
            fills.append(row)
        if kind in ("halt", "release"):
            halted = kind == "halt"
        if verified and row["seq"] > snapshot["as_of_seq"]:
            if kind == "fill" and row["leaves"]:
                orders[row["id"]] = {key: row[key] for key in ("id", "side", "leaves")}
            elif kind in ("fill", "cancel_ack"):
                orders.pop(row["id"], None)

    status = "halted" if halted else ("reconciled" if verified else "await_snapshot")
    ledger = accounting(fills, mark, data["fee_cents"])
    # Broker reports are deduplicated for inventory, but the fee log bills on receipt.
    delivery_costs = data["fee_cents"] * sum(
        row["qty"] for row in data["records"]
        if row["kind"] == "fill" and row["recv_time_ns"] <= data["decision_time_ns"]
    )
    if ledger["net_pnl_cents"] is not None:
        ledger["net_pnl_cents"] += ledger["costs_cents"] - delivery_costs
    ledger["costs_cents"] = delivery_costs
    if not verified:
        return {
            "status": status,
            "working_orders": None,
            "cache_drop_ids": None,
            "cache_add_ids": None,
            "cache_refresh_ids": None,
            "accounting": ledger,
        }

    cache = {row["id"]: row for row in data["local_orders"]}
    return {
        "status": status,
        "working_orders": [orders[oid] for oid in sorted(orders)],
        "cache_drop_ids": sorted(cache.keys() - orders.keys()),
        "cache_add_ids": sorted(orders.keys() - cache.keys()),
        "cache_refresh_ids": sorted(oid for oid in orders.keys() & cache.keys() if orders[oid] != cache[oid]),
        "accounting": ledger,
    }
