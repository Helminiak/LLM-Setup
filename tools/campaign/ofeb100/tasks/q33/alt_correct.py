"""Alternative based on lot prefix ranges and directional order reserves."""
from itertools import accumulate, chain


def settle(book, order_qty, ticks):
    if not book or book[0][0] * order_qty > 0:
        return [*book, [order_qty, ticks]], 0

    remaining = abs(order_qty)
    side = 1 if book[0][0] > 0 else -1
    boundaries = accumulate((abs(n) for n, _ in book), initial=0)
    new_book = []
    pnl_ticks = 0
    start = next(boundaries)
    for (size, entry), end in zip(book, boundaries):
        closed = max(0, min(end, remaining) - start)
        pnl_ticks += side * closed * (ticks - entry)
        if abs(size) > closed:
            new_book.append([size - side * closed, entry])
        start = end
    if remaining > start:
        new_book.append([-side * (remaining - start), ticks])
    return new_book, pnl_ticks * 1250


def assess_portfolio(case):
    checkpoint = case["checkpoint"]
    seq = checkpoint["seq"]
    books = list(checkpoint["lots"])
    active = {order["id"]: (order["leg"], order["qty"]) for order in checkpoint["orders"]}
    proceeds = checkpoint["realized_gross_cents"]
    fees = checkpoint["cost_cents"]
    halt_state = "release"

    visible = (event for event in case["events"] if event["recv_time_ns"] <= case["decision_time_ns"])
    for event in visible:
        kind = event["kind"]
        if kind == "cancel_request":
            continue
        if kind in ("halt", "release"):
            halt_state = kind
            continue
        if kind == "reconcile":
            checkpoint = event["checkpoint"]
            if checkpoint["seq"] >= seq:
                seq = checkpoint["seq"]
                books = list(checkpoint["lots"])
                active = {
                    order["id"]: (order["leg"], order["qty"]) for order in checkpoint["orders"]
                }
                proceeds = checkpoint["realized_gross_cents"]
                fees = checkpoint["cost_cents"]
            continue
        if event["seq"] <= seq:
            continue
        seq = event["seq"]
        order = active.pop(event["id"], None)
        if kind == "fill":
            leg, leaves = order
            filled = event["qty"]
            books[leg], pnl = settle(books[leg], filled, event["price_ticks"])
            proceeds += pnl
            fees += 625 * abs(filled)
            if leaves != filled:
                active[event["id"]] = (leg, leaves - filled)

    def reserves(orders, leg):
        sizes = [qty for order_leg, qty in orders if order_leg == leg]
        return [sum(max(0, qty) for qty in sizes), sum(max(0, -qty) for qty in sizes)]

    leg, size = case["proposal"]["leg"], case["proposal"]["qty"]
    all_orders = list(chain(active.values(), [(leg, size)]))
    position = [sum(qty for qty, _ in book) for book in books]
    endpoints = [
        (n - sell, n + buy)
        for i, n in enumerate(position)
        for buy, sell in [reserves(all_orders, i)]
    ]
    projected = [max(high, -low) for low, high in endpoints]
    aggregate = sum(projected)
    gates = [
        (halt_state == "halt", "halted"),
        (any(size > case["leg_limit"] for size in projected), "leg_limit"),
        (aggregate > case["portfolio_limit"], "portfolio_limit"),
        (True, "approve"),
    ]
    decision = next(reason for blocked, reason in gates if blocked)
    average = [
        [sum(abs(qty) * ticks for qty, ticks in book), abs(n)] if n else None
        for n, book in zip(position, books)
    ]
    unrealized = 1250 * sum(
        sum(n * (mark - entry) for n, entry in book)
        for mark, book in zip(case["marks"], books)
    )
    return {
        "decision": decision,
        "approved_qty": size if decision == "approve" else 0,
        "positions": position,
        "working_qty": [reserves(active.values(), i) for i in range(2)],
        "average_entry_ticks": average,
        "projected_leg_contracts": projected,
        "projected_portfolio_contracts": aggregate,
        "realized_gross_cents": proceeds,
        "unrealized_gross_cents": unrealized,
        "gross_pnl_cents": proceeds + unrealized,
        "cost_cents": fees,
        "net_pnl_cents": proceeds + unrealized - fees,
    }
