"""Replay the supplied synthetic order stream at the receive-time horizon."""


def _event_payload(event):
    return {
        field: value
        for field, value in event.items()
        if field not in ("recv_time_ns", "decision_time_ns")
    }


def _same_payload(first, repeat):
    return first.keys() == repeat.keys() and all(
        type(value) is type(repeat[field]) and value == repeat[field]
        for field, value in first.items()
    )


def _order_fields(record):
    side = record.get("side")
    price = record.get("price_tick")
    quantity = record.get("qty")
    if side not in ("B", "A") or type(price) is not int:
        return None
    if type(quantity) is not int or quantity <= 0:
        return None
    return side, price, quantity


def _load_snapshot(snapshot):
    orders = {}
    for record in snapshot["orders"]:
        order_id = record.get("order_id")
        fields = _order_fields(record)
        if order_id is None or order_id in orders or fields is None:
            return None
        orders[order_id] = fields
    return orders


def _apply(orders, event):
    order_id = event.get("order_id")
    fields = _order_fields(event)
    if order_id is None or fields is None:
        return False

    kind = event.get("kind")
    if kind == "add":
        if order_id in orders:
            return False
        orders[order_id] = fields
        return True

    if order_id not in orders:
        return False
    if kind == "modify":
        side = orders[order_id][0]
        _, price, quantity = fields
        orders[order_id] = (side, price, quantity)
    elif kind == "cancel":
        del orders[order_id]
    else:
        return False
    return True


def solve(events, snapshots, decision_time_ns):
    """Return the visible book and an explicit disposition for the replay."""
    visible = {}
    sessions = set()
    duplicate_count = 0
    conflicting_duplicate = False
    for event in events:
        if event["recv_time_ns"] > decision_time_ns:
            continue
        seq = event["seq"]
        sessions.add(event["session_id"])
        payload = _event_payload(event)
        if seq not in visible:
            visible[seq] = payload
        elif _same_payload(visible[seq], payload):
            duplicate_count += 1
        else:
            conflicting_duplicate = True

    orders = {}
    last_seq = None
    recovered = False
    reason = None
    if conflicting_duplicate:
        reason = "conflicting_duplicate"
    elif not visible:
        reason = "no_data"
    else:
        snapshots_by_seq = {}
        for snapshot in snapshots:
            snapshots_by_seq.setdefault(snapshot["snapshot_seq"], []).append(snapshot)

        for seq in sorted(visible):
            if last_seq is not None and seq != last_seq + 1:
                matching = snapshots_by_seq.get(seq - 1, ())
                if not matching:
                    reason = "unrecovered_gap"
                    break
                books = [_load_snapshot(snapshot) for snapshot in matching]
                if any(book is None for book in books):
                    reason = "invalid_transition"
                    break
                if any(book != books[0] for book in books[1:]):
                    reason = "unrecovered_gap"
                    break
                orders = books[0]
                last_seq = seq - 1
                sessions.update(snapshot["session_id"] for snapshot in matching)
                recovered = True

            if not _apply(orders, visible[seq]):
                reason = "invalid_transition"
                break
            last_seq = seq

    totals = {"B": {}, "A": {}}
    for side, price, quantity in orders.values():
        levels = totals[side]
        levels[price] = levels.get(price, 0) + quantity

    result = {
        "status": "recovered" if recovered else "complete",
        "last_seq": last_seq,
        "duplicate_count": duplicate_count,
        "sessions": sorted(sessions),
        "bids": [[price, quantity] for price, quantity in sorted(totals["B"].items())],
        "asks": [[price, quantity] for price, quantity in sorted(totals["A"].items())],
    }
    if reason is not None:
        result["status"] = "abstain"
        result["reason"] = reason
    return result
