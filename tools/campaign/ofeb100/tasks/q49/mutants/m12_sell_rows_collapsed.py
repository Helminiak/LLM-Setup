# violates: deterministic_clearing, rule4_sum_all_rows_both_sides
"""Direct integer enumeration of the synthetic auction ladder.

Defect probe for q49-03: supply collapses duplicate sell rows at the same
limit price through dict() instead of summing every sell row (Q49-R4).
"""


def project(request):
    result = {
        "status": "auction_closed",
        "price_tick": None,
        "matched_lots": None,
        "imbalance_lots": None,
    }
    when = request["decision_time_ns"]
    if when >= request["auction_time_ns"]:
        return result

    visible = [
        snapshot
        for snapshot in request["snapshots"]
        if snapshot["session_id"] == request["session_id"]
        and snapshot["phase"] == request["phase"]
        and snapshot["recv_time_ns"] <= when
    ]
    if not visible:
        return dict(result, status="missing")

    book = max(visible, key=lambda snapshot: (snapshot["event_time_ns"], snapshot["revision"]))
    if when - book["event_time_ns"] > request["max_age_ns"]:
        return dict(result, status="stale")
    if book["quality"] == "incomplete":
        return dict(result, status="incomplete")

    collapsed_sells = dict(book["sells"])
    best_rank = None
    for price in range(request["min_tick"], request["max_tick"] + 1):
        demand = book["market_buy_lots"] + sum(lots for limit, lots in book["buys"] if limit >= price)
        supply = book["market_sell_lots"] + sum(lots for limit, lots in collapsed_sells.items() if limit <= price)
        matched = min(demand, supply)
        imbalance = demand - supply
        distance = abs(2 * price - request["reference_half_ticks"])
        rank = (-matched, abs(imbalance), distance, price)
        if best_rank is None or rank < best_rank:
            best_rank = rank
            best = (price, matched, imbalance)

    price, matched, imbalance = best
    if matched == 0:
        return dict(result, status="no_match")
    return dict(result, status="ok", price_tick=price, matched_lots=matched, imbalance_lots=imbalance)