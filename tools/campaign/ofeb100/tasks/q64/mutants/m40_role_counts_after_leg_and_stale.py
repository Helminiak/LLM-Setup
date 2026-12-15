# violates: precedence_rule3_outranks_leg_mismatch_and_stale
def assess(packet):
    def early(status):
        return {"status": status, "direction": None, "edge_cents": 0}

    max_age = packet["max_age"]
    threshold = packet["threshold_cents"]
    cost = packet["cost_cents"]
    now = packet["now"]
    reference = packet["reference"]
    quotes = packet["quotes"]

    if max_age < 0 or threshold < 0 or cost < 0:
        return early("invalid")
    for role in ("near", "far", "spread"):
        if role not in reference or not isinstance(reference[role], str) or not reference[role]:
            return early("invalid")

    by_role = {"near": [], "far": [], "spread": []}
    seen = set()
    for item in quotes:
        ident, role, symbol, bid, ask, ts = item
        if ident <= 0 or ident in seen:
            return early("invalid")
        seen.add(ident)
        if role not in by_role:
            return early("invalid")
        if bid > ask:
            return early("invalid")
        if ts > now:
            return early("invalid")
        by_role[role].append((ident, symbol, bid, ask, ts))

    singles = {role: by_role[role][0] for role in ("near", "far", "spread") if len(by_role[role]) == 1}
    for role in ("near", "far", "spread"):
        if role in singles and singles[role][1] != reference[role]:
            return early("leg_mismatch")
    for role in ("near", "far", "spread"):
        if role in singles and now - singles[role][4] > max_age:
            return early("stale")
    for role in ("near", "far", "spread"):
        if not by_role[role]:
            return early("incomplete")
    for role in ("near", "far", "spread"):
        if len(by_role[role]) > 1:
            return early("ambiguous")

    chosen = {role: by_role[role][0] for role in ("near", "far", "spread")}

    near = chosen["near"]
    far = chosen["far"]
    spread = chosen["spread"]

    near_bid = near[2] * 1250
    near_ask = near[3] * 1250
    far_bid = far[2] * 1250
    far_ask = far[3] * 1250
    spread_bid = spread[2] * 250
    spread_ask = spread[3] * 250

    synthetic_bid = near_bid - far_ask
    synthetic_ask = near_ask - far_bid

    edge_buy = synthetic_bid - spread_ask - cost
    edge_sell = spread_bid - synthetic_ask - cost

    if edge_buy >= edge_sell:
        best = edge_buy
        direction = "buy_spread"
    else:
        best = edge_sell
        direction = "sell_spread"

    if best >= threshold:
        return {"status": "opportunity", "direction": direction, "edge_cents": best}
    return {"status": "no_arb", "direction": None, "edge_cents": best}
