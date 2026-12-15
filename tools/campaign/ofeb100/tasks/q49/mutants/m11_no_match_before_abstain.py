# violates: abstain_on_insufficient_book, rule3_abstentions_precede_rule5_no_match
"""Direct integer enumeration of the synthetic auction ladder.

Defect probe for q49-02: the ladder is computed and a zero-lot result returns
no_match before the rule-3 staleness and incomplete abstentions are checked,
so rule-3 precedence over rule 5 is unfalsified (Q49-R3, Q49-R5).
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

    best_rank = None
    for price in range(request["min_tick"], request["max_tick"] + 1):
        demand = book["market_buy_lots"] + sum(lots for limit, lots in book["buys"] if limit >= price)
        supply = book["market_sell_lots"] + sum(lots for limit, lots in book["sells"] if limit <= price)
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
    if when - book["event_time_ns"] > request["max_age_ns"]:
        return dict(result, status="stale")
    if book["quality"] == "incomplete":
        return dict(result, status="incomplete")
    return dict(result, status="ok", price_tick=price, matched_lots=matched, imbalance_lots=imbalance)