def _empty(status, next_seq):
    return {
        "status": status,
        "next_seq": next_seq,
        "bids": None,
        "asks": None,
        "ahead_qty": None,
    }


def _levels(book, side, reverse):
    prices = {order["price"] for order in book if order["side"] == side}
    result = []
    for price in sorted(prices, reverse=reverse):
        orders = [
            {"order_id": order["order_id"], "qty": order["qty"]}
            for order in book
            if order["side"] == side and order["price"] == price
        ]
        result.append({"price_ticks": price, "orders": orders})
    return result


def reconstruct(case):
    decision = case["decision_time_ns"]
    active = None
    for session in case["sessions"]:
        if session["open_ns"] <= decision < session["close_ns"]:
            active = session["session"]
            break
    if active is None:
        return _empty("CLOSED", None)

    eligible = [
        event for event in case["events"]
        if event["session"] == active and event["recv_time_ns"] <= decision
    ]
    snapshots = [event for event in eligible if event["kind"] == "snapshot"]
    if not snapshots:
        return _empty("UNSYNCED", None)

    snapshot = max(snapshots, key=lambda event: event["through_seq"])
    watermark = snapshot["through_seq"]
    book = [
        {
            "order_id": order["order_id"],
            "side": order["side"],
            "price": order["price_ticks"],
            "qty": order["qty"],
        }
        for order in snapshot["orders"]
    ]

    by_seq = {}
    for event in eligible:
        if event["kind"] != "snapshot" and event["seq"] > watermark:
            by_seq[event["seq"]] = event

    next_seq = watermark + 1
    for seq in sorted(by_seq):
        if seq != next_seq:
            return _empty("GAP", next_seq)
        event = by_seq[seq]
        kind = event["kind"]
        if kind == "add":
            book.append({
                "order_id": event["order_id"],
                "side": event["side"],
                "price": event["price_ticks"],
                "qty": event["qty"],
            })
        elif kind == "modify":
            for index, order in enumerate(book):
                if order["order_id"] == event["order_id"]:
                    same_price = order["price"] == event["price_ticks"]
                    priority = same_price and event["qty"] <= order["qty"]
                    if priority:
                        order["qty"] = event["qty"]
                    else:
                        moved = {
                            "order_id": order["order_id"],
                            "side": order["side"],
                            "price": event["price_ticks"],
                            "qty": event["qty"],
                        }
                        del book[index]
                        book.append(moved)
                    break
        elif kind == "execute":
            for index, order in enumerate(book):
                if order["order_id"] == event["order_id"]:
                    order["qty"] -= event["qty"]
                    if order["qty"] == 0:
                        del book[index]
                    break
        elif kind == "cancel":
            for index, order in enumerate(book):
                if order["order_id"] == event["order_id"]:
                    del book[index]
                    break
        next_seq += 1

    bids = _levels(book, "bid", True)
    asks = _levels(book, "ask", False)
    ahead = {}
    for probe in case["probes"]:
        found = None
        total = 0
        for order in book:
            if order["order_id"] == probe:
                found = order
                break
        if found is not None:
            for order in book:
                if (
                    order["side"] == found["side"]
                    and order["price"] == found["price"]
                ):
                    if order["order_id"] == probe:
                        break
                    total += order["qty"]
        ahead[probe] = None if found is None else total

    return {
        "status": "LIVE",
        "next_seq": next_seq,
        "bids": bids,
        "asks": asks,
        "ahead_qty": ahead,
    }
