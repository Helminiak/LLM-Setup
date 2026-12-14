def _integer(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _empty_result():
    return {
        "status": "invalid", "reason": "invalid",
        "filled_qty": 0, "unfilled_qty": 0,
        "touch_filled_qty": 0, "traded_qty": 0,
        "fill_delta": 0, "fill_delta_sign": 0,
        "queue_reduction": 0, "ahead_remaining": 0,
    }


def _check(packet):
    """Return the validated fields as a tuple, or None when the packet is malformed."""
    if not isinstance(packet, dict):
        return None
    price = packet.get("order_price")
    size = packet.get("order_qty")
    ahead = packet.get("queue_ahead")
    rows = packet.get("events")
    if not _integer(price) or not _integer(size) or size < 1:
        return None
    if not _integer(ahead) or ahead < 0:
        return None
    if not isinstance(rows, list) or len(rows) == 0:
        return None
    seqs = []
    parsed = []
    for row in rows:
        if not isinstance(row, list) or len(row) != 4:
            return None
        seq, kind, level, qty = row
        if not _integer(seq) or seq < 1 or seq in seqs:
            return None
        if kind != "trade" and kind != "cancel":
            return None
        if not isinstance(kind, str):
            return None
        if not _integer(level) or not _integer(qty) or qty < 1:
            return None
        seqs.append(seq)
        parsed.append((seq, kind, level, qty))
    parsed.sort(key=lambda item: item[0])
    return price, size, ahead, parsed


def assess(packet):
    checked = _check(packet)
    if checked is None:
        return _empty_result()

    price, size, ahead0, rows = checked

    front = ahead0          # contracts still ahead of our order
    got = 0                 # contracts of our order filled
    touched_volume = 0      # total trade volume printed at our price

    for _seq, kind, level, qty in rows:
        if level != price:
            continue
        if kind == "cancel":
            front = front - min(front, qty)
            continue
        touched_volume += qty
        consumed = min(front, qty)
        front -= consumed
        surplus = qty - consumed
        if surplus > 0:
            got += min(surplus, size - got)

    naive = min(size, touched_volume)
    difference = got - naive
    if difference == 0:
        sign = 0
    elif difference < 0:
        sign = -1
    else:
        sign = 1

    if touched_volume == 0:
        status = "unfilled"
        reason = "no_touch"
    elif got == 0:
        status = "unfilled"
        reason = "touch_queue_not_depleted"
    elif got == size:
        status = "filled"
        reason = "complete_fill"
    else:
        status = "partial"
        reason = "partial_fill_queue_depleted"

    return {
        "status": status,
        "reason": reason,
        "filled_qty": got,
        "unfilled_qty": size - got,
        "touch_filled_qty": naive,
        "traded_qty": touched_volume,
        "fill_delta": difference,
        "fill_delta_sign": sign,
        "queue_reduction": ahead0 - front,
        "ahead_remaining": front,
    }
