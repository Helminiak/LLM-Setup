def assess(packet):
    def blank(code):
        return {"status": code, "direction": None, "edge_cents": 0}

    reference = packet["reference"]
    if packet["max_age"] < 0 or packet["threshold_cents"] < 0 or packet["cost_cents"] < 0:
        return blank("invalid")
    roles = ("near", "far", "spread")
    if any(role not in reference or not isinstance(reference[role], str) or not reference[role] for role in roles):
        return blank("invalid")

    buckets = {role: [] for role in roles}
    used_ids = set()
    for item in packet["quotes"]:
        ident, role, symbol, bid, ask, stamp = item
        if (ident <= 0 or ident in used_ids or role not in buckets
                or bid > ask or stamp > packet["now"]):
            return blank("invalid")
        used_ids.add(ident)
        buckets[role].append(item)

    if any(len(buckets[role]) == 0 for role in roles):
        return blank("incomplete")
    if any(len(buckets[role]) != 1 for role in roles):
        return blank("ambiguous")

    picked = {role: buckets[role][0] for role in roles}
    if any(picked[role][2] != reference[role] for role in roles):
        return blank("leg_mismatch")
    if any(packet["now"] - picked[role][5] > packet["max_age"] for role in roles):
        return blank("stale")

    rate = {"near": 1250, "far": 1250, "spread": 250}
    book = {}
    for role in roles:
        row = picked[role]
        book[role] = (row[3] * rate[role], row[4] * rate[role])

    synthetic_bid = book["near"][0] - book["far"][1]
    synthetic_ask = book["near"][1] - book["far"][0]
    fee = packet["cost_cents"]
    buy_edge = synthetic_bid - book["spread"][1] - fee
    sell_edge = book["spread"][0] - synthetic_ask - fee

    if sell_edge > buy_edge:
        best, side = sell_edge, "sell_spread"
    else:
        best, side = buy_edge, "buy_spread"

    if best < packet["threshold_cents"]:
        return {"status": "no_arb", "direction": None, "edge_cents": best}
    return {"status": "opportunity", "direction": side, "edge_cents": best}
