# violates: invalid_rejection
def _is_int(v):
    return type(v) is int


def _blank(status, reason):
    return {
        "status": status,
        "reason": reason,
        "filled_qty": 0,
        "unfilled_qty": 0,
        "fill_ticks_total": 0,
        "notional_cents": 0,
        "levels_used": 0,
        "slippage_cents": 0,
        "tick_value_cents": 0,
    }


def _valid(packet):
    if type(packet) is not dict:
        return False
    kind = packet.get("instrument_kind")
    if kind not in ("outright", "spread"):
        return False
    if packet.get("side") not in ("buy", "sell"):
        return False
    qty = packet.get("qty")
    if not (_is_int(qty) or (kind == "spread" and type(qty) is bool)) or qty <= 0:
        return False
    outright = kind == "outright"
    limit = packet.get("limit_price_ticks")
    if not (_is_int(limit) or (kind == "spread" and type(limit) is bool)):
        return False
    if outright and limit <= 0:
        return False
    decision = packet.get("decision_price_ticks")
    if not (_is_int(decision) or (kind == "spread" and type(decision) is bool)):
        return False
    if outright and decision <= 0:
        return False
    for key in ("bids", "asks"):
        levels = packet.get(key)
        if type(levels) is not list or not levels:
            return False
        seen = set()
        for row in levels:
            if type(row) is not list or len(row) != 2:
                return False
            price, amount = row
            if not (_is_int(price) or (kind == "spread" and type(price) is bool)):
                return False
            if outright and price <= 0:
                return False
            if not (_is_int(amount) or (kind == "spread" and type(amount) is bool)) or amount <= 0:
                return False
            if price in seen:
                return False
            seen.add(price)
    best_bid = max(row[0] for row in packet["bids"])
    best_ask = min(row[0] for row in packet["asks"])
    if best_bid >= best_ask:
        return False
    return True


def assess(packet):
    if not _valid(packet):
        return _blank("invalid", "invalid")

    kind = packet["instrument_kind"]
    tick_cents = 1250 if kind == "outright" else 250
    side = packet["side"]
    qty = packet["qty"]
    limit = packet["limit_price_ticks"]
    decision = packet["decision_price_ticks"]
    bids = [[row[0], row[1]] for row in packet["bids"]]
    asks = [[row[0], row[1]] for row in packet["asks"]]
    bids.sort(key=lambda row: -row[0])
    asks.sort(key=lambda row: row[0])
    best_bid = bids[0][0]
    best_ask = asks[0][0]

    if side == "buy":
        if best_ask > limit:
            out = _blank("unfilled", "limit_not_marketable")
            out["unfilled_qty"] = qty
            out["tick_value_cents"] = tick_cents
            return out
        eligible = [row for row in asks if row[0] <= limit]
        direction = 1
    else:
        if best_bid < limit:
            out = _blank("unfilled", "limit_not_marketable")
            out["unfilled_qty"] = qty
            out["tick_value_cents"] = tick_cents
            return out
        eligible = [row for row in bids if row[0] >= limit]
        direction = -1

    remaining = qty
    filled = 0
    ticks_total = 0
    notional = 0
    levels_used = 0
    slippage = 0
    for price, amount in eligible:
        if remaining == 0:
            break
        take = amount if amount < remaining else remaining
        if take <= 0:
            continue
        filled += take
        remaining -= take
        levels_used += 1
        ticks_total += price * take
        notional += price * take * tick_cents
        slippage += direction * (price - decision) * take * tick_cents

    status = "filled" if remaining == 0 else "depth_exhausted"
    reason = "filled" if remaining == 0 else "depth_exhausted"
    return {
        "status": status,
        "reason": reason,
        "filled_qty": filled,
        "unfilled_qty": qty - filled,
        "fill_ticks_total": ticks_total,
        "notional_cents": notional,
        "levels_used": levels_used,
        "slippage_cents": slippage,
        "tick_value_cents": tick_cents,
    }
