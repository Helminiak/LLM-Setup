# violates: cancel_semantics
def _is_int(v):
    return type(v) is int


def _invalid():
    return {
        "status": "invalid",
        "reason": "invalid",
        "filled_qty": 0,
        "unfilled_qty": 0,
        "touch_filled_qty": 0,
        "traded_qty": 0,
        "fill_delta": 0,
        "fill_delta_sign": 0,
        "queue_reduction": 0,
        "ahead_remaining": 0,
    }


def _valid(packet):
    if type(packet) is not dict:
        return False
    if not _is_int(packet.get("order_price")):
        return False
    if not _is_int(packet.get("order_qty")) or packet["order_qty"] <= 0:
        return False
    if not _is_int(packet.get("queue_ahead")) or packet["queue_ahead"] < 0:
        return False
    events = packet.get("events")
    if type(events) is not list or not events:
        return False
    seen = set()
    for event in events:
        if type(event) is not list or len(event) != 4:
            return False
        seq, kind, price, qty = event
        if not _is_int(seq) or seq < 1 or seq in seen:
            return False
        seen.add(seq)
        if type(kind) is not str or kind not in ("trade", "cancel"):
            return False
        if not _is_int(price):
            return False
        if not _is_int(qty) or qty <= 0:
            return False
    return True


def assess(packet):
    if not _valid(packet):
        return _invalid()

    order_price = packet["order_price"]
    order_qty = packet["order_qty"]
    ahead = packet["queue_ahead"]
    events = sorted(packet["events"], key=lambda row: row[0])

    filled = 0
    traded = 0
    for seq, kind, price, qty in events:
        if price != order_price:
            continue
        if kind == "cancel":
            traded += qty
            take = qty if qty < ahead else ahead
            ahead -= take
            leftover = qty - take
            if leftover > 0 and filled < order_qty:
                room = order_qty - filled
                filled += leftover if leftover < room else room
        else:
            traded += qty
            take = qty if qty < ahead else ahead
            ahead -= take
            remainder = qty - take
            if remainder > 0 and filled < order_qty:
                room = order_qty - filled
                filled += remainder if remainder < room else room

    touch_filled = order_qty if traded > order_qty else traded
    unfilled = order_qty - filled
    delta = filled - touch_filled
    if delta < 0:
        delta_sign = -1
    elif delta > 0:
        delta_sign = 1
    else:
        delta_sign = 0

    if traded == 0:
        status, reason = "unfilled", "no_touch"
    elif filled == 0:
        status, reason = "unfilled", "touch_queue_not_depleted"
    elif filled == order_qty:
        status, reason = "filled", "complete_fill"
    else:
        status, reason = "partial", "partial_fill_queue_depleted"

    return {
        "status": status,
        "reason": reason,
        "filled_qty": filled,
        "unfilled_qty": unfilled,
        "touch_filled_qty": touch_filled,
        "traded_qty": traded,
        "fill_delta": delta,
        "fill_delta_sign": delta_sign,
        "queue_reduction": packet["queue_ahead"] - ahead,
        "ahead_remaining": ahead,
    }
