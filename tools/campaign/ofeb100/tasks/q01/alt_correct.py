def reconstruct(case):
    result = dict(status="CLOSED", next_seq=None, bids=None, asks=None, ahead_qty=None)
    now = case["decision_time_ns"]
    sessions = {s["session"] for s in case["sessions"] if s["open_ns"] <= now < s["close_ns"]}
    if not sessions:
        return result
    visible = [e for e in case["events"] if e["session"] in sessions and e["recv_time_ns"] <= now]
    base = max((e for e in visible if e["kind"] == "snapshot"),
               key=lambda e: e["through_seq"], default=None)
    if base is None:
        result["status"] = "UNSYNCED"
        return result

    # Preserve priority with a global list. Filtering by level recovers each FIFO.
    queue = [dict(o) for o in base["orders"]]
    pending = {e["seq"]: e for e in visible if "seq" in e and e["seq"] > base["through_seq"]}
    seq = base["through_seq"] + 1
    while seq in pending:
        e = pending.pop(seq)
        seq += 1
        kind = e["kind"]
        if kind == "trade_correction":
            continue
        if kind == "add":
            queue.append(dict(e))
            continue
        item = next(o for o in queue if o["order_id"] == e["order_id"])
        if kind == "modify":
            if item["price_ticks"] != e["price_ticks"] or e["qty"] > item["qty"]:
                queue.remove(item)
                queue.append(item)
            item.update(price_ticks=e["price_ticks"], qty=e["qty"])
        elif kind == "execute" and item["qty"] > e["qty"]:
            item["qty"] -= e["qty"]
        else:
            queue.remove(item)

    result["next_seq"] = seq
    if pending:
        result["status"] = "GAP"
        return result
    result.update(status="LIVE", bids=[], asks=[], ahead_qty=dict.fromkeys(case["probes"]))
    for side in ("bid", "ask"):
        prices = {o["price_ticks"] for o in queue if o["side"] == side}
        for price in sorted(prices, reverse=side == "bid"):
            orders = []
            for o in queue:
                if (o["side"], o["price_ticks"]) != (side, price):
                    continue
                if o["order_id"] in result["ahead_qty"]:
                    result["ahead_qty"][o["order_id"]] = sum(x["qty"] for x in orders)
                orders.append(dict(order_id=o["order_id"], qty=o["qty"]))
            result[side + "s"].append(dict(price_ticks=price, orders=orders))
    return result
