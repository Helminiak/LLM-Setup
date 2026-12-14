"""Sweep the breakpoints of the two cumulative order curves."""

from collections import defaultdict


def visible_book(request):
    latest = (-1, -1)
    book = None
    target = (request["session_id"], request["phase"])
    for snapshot in request["snapshots"]:
        stream = (snapshot["session_id"], snapshot["phase"])
        timestamp = snapshot["event_time_ns"]
        version = (timestamp, snapshot["revision"])
        if stream == target and snapshot["recv_time_ns"] <= request["decision_time_ns"] and version > latest:
            latest = version
            book = snapshot
    return book


def price_bands(request, book):
    low, high = request["min_tick"], request["max_tick"]
    demand, supply = book["market_buy_lots"], book["market_sell_lots"]
    buy_changes = defaultdict(int)
    sell_changes = defaultdict(int)
    for limit, lots in book["buys"]:
        if limit >= low:
            demand += lots
            if limit < high:
                buy_changes[limit + 1] -= lots
    for limit, lots in book["sells"]:
        if limit <= low:
            supply += lots
        elif limit <= high:
            sell_changes[limit] += lots

    breaks = sorted({low, high + 1} | buy_changes.keys() | sell_changes.keys())
    reference_floor = request["reference_half_ticks"] // 2
    for start, stop in zip(breaks, breaks[1:]):
        demand += buy_changes[start]
        supply += sell_changes[start]
        price = min(max(reference_floor, start), stop - 1)
        yield price, min(demand, supply), demand - supply


def project(request):
    price = matched = imbalance = None
    when = request["decision_time_ns"]
    if when >= request["auction_time_ns"]:
        status = "auction_closed"
    else:
        book = visible_book(request)
        if book is None:
            status = "missing"
        elif book["event_time_ns"] < when - request["max_age_ns"]:
            status = "stale"
        elif book["quality"] == "incomplete":
            status = "incomplete"
        else:
            reference = request["reference_half_ticks"]
            winner = max(
                price_bands(request, book),
                key=lambda band: (band[1], -abs(band[2]), -abs(2 * band[0] - reference), -band[0]),
            )
            if winner[1] > 0:
                status = "ok"
                price, matched, imbalance = winner
            else:
                status = "no_match"
    return {"status": status, "price_tick": price, "matched_lots": matched, "imbalance_lots": imbalance}
