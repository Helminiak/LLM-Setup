def _integer(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _result(status, reason):
    return {
        "status": status, "reason": reason,
        "filled_qty": 0, "unfilled_qty": 0,
        "fill_ticks_total": 0, "notional_cents": 0,
        "levels_used": 0, "slippage_cents": 0,
        "tick_value_cents": 0,
    }


def _check(packet):
    if not isinstance(packet, dict):
        return None
    kind = packet.get("instrument_kind")
    if kind not in ("outright", "spread"):
        return None
    side = packet.get("side")
    if side not in ("buy", "sell"):
        return None
    if not _integer(packet.get("qty")) or packet["qty"] <= 0:
        return None
    strict_price = kind == "outright"
    limit = packet.get("limit_price_ticks")
    decision = packet.get("decision_price_ticks")
    if not _integer(limit) or not _integer(decision):
        return None
    if strict_price and (limit <= 0 or decision <= 0):
        return None
    books = []
    for name in ("bids", "asks"):
        rows = packet.get(name)
        if not isinstance(rows, list) or not rows:
            return None
        cleaned = []
        prices = set()
        for item in rows:
            if not isinstance(item, list) or len(item) != 2:
                return None
            p, q = item
            if not _integer(p) or not _integer(q):
                return None
            if strict_price and p <= 0:
                return None
            if q <= 0 or p in prices:
                return None
            prices.add(p)
            cleaned.append((p, q))
        books.append(cleaned)
    bids, asks = books
    if max(p for p, _ in bids) >= min(p for p, _ in asks):
        return None
    return (kind, side, packet["qty"], limit, decision, bids, asks)


def assess(packet):
    parsed = _check(packet)
    if parsed is None:
        return _result("invalid", "invalid")
    kind, side, qty, limit, decision, bids, asks = parsed
    tick = 250 if kind == "spread" else 1250

    if side == "buy":
        top = min(p for p, _ in asks)
        if top > limit:
            out = _result("unfilled", "limit_not_marketable")
            out["unfilled_qty"] = qty
            out["tick_value_cents"] = tick
            return out
        ladder = sorted((p, q) for p, q in asks if p <= limit)
        sign = 1
    else:
        top = max(p for p, _ in bids)
        if top < limit:
            out = _result("unfilled", "limit_not_marketable")
            out["unfilled_qty"] = qty
            out["tick_value_cents"] = tick
            return out
        ladder = sorted(((p, q) for p, q in bids if p >= limit), reverse=True)
        sign = -1

    left = qty
    got = 0
    raw = 0
    cash = 0
    used = 0
    cost = 0
    for p, q in ladder:
        if left <= 0:
            break
        take = min(left, q)
        left -= take
        got += take
        used += 1
        raw += p * take
        cash += p * take * tick
        cost += sign * (p - decision) * take * tick
    if left == 0:
        status, reason = "filled", "filled"
    else:
        status, reason = "depth_exhausted", "depth_exhausted"
    return {
        "status": status, "reason": reason,
        "filled_qty": got, "unfilled_qty": left,
        "fill_ticks_total": raw, "notional_cents": cash,
        "levels_used": used, "slippage_cents": cost,
        "tick_value_cents": tick,
    }
