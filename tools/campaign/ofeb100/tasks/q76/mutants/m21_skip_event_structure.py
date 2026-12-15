# violates: validation_precedence
TICK_CENTS = {"outright": 1250, "calendar_spread": 250}

EVENT_KEYS = {
    "submit": {"seq", "event_id", "order_id", "type", "side", "qty", "price_tick"},
    "replace_request": {"seq", "event_id", "order_id", "type", "replace_id", "qty", "price_tick"},
    "replace_ack": {"seq", "event_id", "order_id", "type", "replace_id"},
    "fill": {"seq", "event_id", "order_id", "type", "fill_id", "qty"},
    "cancel_ack": {"seq", "event_id", "order_id", "type"},
}


def _zero(status):
    return {"status": status, "fills": [], "position": 0,
            "realized_pnl_cents": 0, "fees_cents": 0, "net_realized_cents": 0}


def _is_int(value):
    return type(value) is int


def _positive(value):
    return _is_int(value) and value > 0


def _event_ok(ev):
    if type(ev) is not dict:
        return False
    kind = ev.get("type")
    if not isinstance(kind, str) or kind not in EVENT_KEYS or set(ev) != EVENT_KEYS[kind]:
        return False
    if not _is_int(ev["seq"]) or ev["seq"] < 0:
        return False
    if not _positive(ev["event_id"]) or not _positive(ev["order_id"]):
        return False
    if kind == "submit":
        return ev["side"] in ("buy", "sell") and _positive(ev["qty"]) and _positive(ev["price_tick"])
    if kind == "replace_request":
        return _positive(ev["replace_id"]) and _positive(ev["qty"]) and _positive(ev["price_tick"])
    if kind == "replace_ack":
        return _positive(ev["replace_id"])
    if kind == "fill":
        return _positive(ev["fill_id"]) and _positive(ev["qty"])
    return True


def process(packet):
    if type(packet) is not dict or set(packet) != {"leg", "fee_per_contract_cents", "events"}:
        return _zero("invalid")
    fee = packet["fee_per_contract_cents"]
    events = packet["events"]
    if type(packet["leg"]) is not str or not _is_int(fee) or fee < 0 or type(events) is not list:
        return _zero("invalid")

    event_ids = set()
    fill_ids = set()
    for ev in events:
        if type(ev) is not dict:
            continue
        if not isinstance(ev.get("type"), str) or ev.get("type") not in EVENT_KEYS:
            continue
        if not _event_ok(ev):
            return _zero("invalid")
        if ev["event_id"] in event_ids:
            return _zero("invalid")
        event_ids.add(ev["event_id"])
        if ev["type"] == "fill":
            if ev["fill_id"] in fill_ids:
                return _zero("invalid")
            fill_ids.add(ev["fill_id"])

    tick_cents = TICK_CENTS.get(packet["leg"])
    if tick_cents is None:
        return _zero("unknown_leg")

    ordered = sorted((e for e in events if type(e) is dict and isinstance(e.get("type"), str) and e.get("type") in EVENT_KEYS),
                     key=lambda e: (e["seq"], e["event_id"]))
    orders = {}
    used_replace = set()
    fills = []

    for ev in ordered:
        kind = ev["type"]
        oid = ev["order_id"]
        if kind == "submit":
            if oid in orders:
                return _zero("protocol")
            orders[oid] = {"side": ev["side"], "price": ev["price_tick"],
                           "remaining": ev["qty"], "pending": None, "cancelled": False}
            continue
        order = orders.get(oid)
        if order is None or order["cancelled"]:
            return _zero("protocol")
        if kind == "replace_request":
            rid = ev["replace_id"]
            if rid in used_replace or order["pending"] is not None or order["remaining"] == 0:
                return _zero("protocol")
            used_replace.add(rid)
            order["pending"] = {"replace_id": rid, "qty": ev["qty"], "price_tick": ev["price_tick"]}
        elif kind == "replace_ack":
            pending = order["pending"]
            if pending is None or pending["replace_id"] != ev["replace_id"]:
                return _zero("protocol")
            order["price"] = pending["price_tick"]
            order["remaining"] = pending["qty"]
            order["pending"] = None
        elif kind == "cancel_ack":
            if order["pending"] is not None:
                return _zero("ambiguous_race")
            if order["remaining"] == 0:
                return _zero("protocol")
            order["cancelled"] = True
            order["remaining"] = 0
        elif kind == "fill":
            if order["pending"] is not None:
                return _zero("ambiguous_race")
            if ev["qty"] > order["remaining"]:
                return _zero("overfill")
            order["remaining"] -= ev["qty"]
            fills.append((ev["fill_id"], order["side"], ev["qty"], order["price"]))

    lots = []
    realized = 0
    filled_qty = 0
    for fill_id, side, qty, price in fills:
        sign = 1 if side == "buy" else -1
        rem = qty
        filled_qty += qty
        while rem > 0 and lots and lots[0][0] == -sign:
            lot_sign, lot_qty, lot_price = lots[0]
            matched = rem if rem < lot_qty else lot_qty
            realized += (price - lot_price) * matched * tick_cents * lot_sign
            rem -= matched
            if matched == lot_qty:
                lots.pop(0)
            else:
                lots[0][1] = lot_qty - matched
        if rem > 0:
            lots.append([sign, rem, price])

    position = 0
    for lot in lots:
        position += lot[0] * lot[1]
    fees = fee * filled_qty
    return {"status": "ok",
            "fills": sorted(row[0] for row in fills),
            "position": position,
            "realized_pnl_cents": realized,
            "fees_cents": fees,
            "net_realized_cents": realized - fees}
