"""Independent implementation of the Q02 synthetic book replay contract."""


def _valid_order_fields(record):
    return (
        record.get("side") in ("B", "A")
        and type(record.get("price_tick")) is int
        and type(record.get("qty")) is int
        and record["qty"] > 0
    )


def solve(events, snapshots, decision_time_ns):
    book = {}
    sessions = set()
    duplicate_count = 0
    last_seq = None

    def result(status, reason=None):
        levels = {"B": {}, "A": {}}
        for side, price, qty in book.values():
            side_levels = levels[side]
            side_levels[price] = side_levels.get(price, 0) + qty
        output = {
            "status": status,
            "last_seq": last_seq,
            "duplicate_count": duplicate_count,
            "sessions": sorted(sessions),
            "bids": [[price, qty] for price, qty in sorted(levels["B"].items())],
            "asks": [[price, qty] for price, qty in sorted(levels["A"].items())],
        }
        if reason is not None:
            output["reason"] = reason
        return output

    eligible = sorted(
        (event for event in events if event["recv_time_ns"] <= decision_time_ns),
        key=lambda event: (event["seq"], event["recv_time_ns"]),
    )
    if not eligible:
        return result("abstain", "no_data")

    unique = {}
    for event in eligible:
        seq = event["seq"]
        identity = {field: value for field, value in event.items() if field != "recv_time_ns"}
        if seq not in unique:
            unique[seq] = identity
        elif unique[seq] == identity:
            duplicate_count += 1
        else:
            return result("abstain", "conflicting_duplicate")

    snapshots_by_seq = {snapshot["snapshot_seq"]: snapshot for snapshot in snapshots}
    expected = eligible[0]["seq"]
    status = "complete"
    for seq, event in unique.items():
        if seq != expected:
            snapshot = snapshots_by_seq.get(seq - 1)
            if snapshot is None:
                return result("abstain", "unrecovered_gap")
            restored = {}
            for order in snapshot["orders"]:
                order_id = order["order_id"]
                if order_id in restored or not _valid_order_fields(order):
                    return result("abstain", "invalid_transition")
                restored[order_id] = (order["side"], order["price_tick"], order["qty"])
            book = restored
            sessions.add(snapshot["session_id"])
            last_seq = seq - 1
            status = "recovered"

        if not _valid_order_fields(event):
            return result("abstain", "invalid_transition")
        order_id = event["order_id"]
        kind = event["kind"]
        if kind == "add" and order_id not in book:
            book[order_id] = (event["side"], event["price_tick"], event["qty"])
        elif kind == "modify" and order_id in book:
            book[order_id] = (book[order_id][0], event["price_tick"], event["qty"])
        elif kind == "cancel" and order_id in book:
            del book[order_id]
        else:
            return result("abstain", "invalid_transition")
        sessions.add(event["session_id"])
        last_seq = seq
        expected = seq + 1

    return result(status)
