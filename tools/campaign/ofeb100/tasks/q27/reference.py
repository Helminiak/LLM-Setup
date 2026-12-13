def reconcile_cancel_replace(payload):
    import math

    def reduce_pair(n, d):
        if d == 0:
            raise ValueError("zero denominator")
        if n == 0:
            return [0, 1]
        g = math.gcd(abs(n), abs(d))
        n //= g
        d //= g
        if d < 0:
            n, d = -n, -d
        return [n, d]

    pos = int(payload["initial_position"]["qty"])
    avg = reduce_pair(int(payload["initial_position"]["avg_entry_ticks"][0]),
                      int(payload["initial_position"]["avg_entry_ticks"][1]))
    realized = 0
    fees = 0
    chain = payload["chain"]
    root = chain["root_order_id"]
    side = 1 if chain["side"] == "BUY" else -1
    known = {root}
    active = root
    target = int(chain["initial_qty"])
    cancelled = set()
    seen = set()
    filled = 0

    def apply_fill(signed_qty, price):
        nonlocal pos, avg, realized
        incoming = signed_qty
        if pos == 0:
            pos = incoming
            avg = [price, 1]
            return
        same = (pos > 0 and incoming > 0) or (pos < 0 and incoming < 0)
        if same:
            old_n, old_d = avg
            old_abs = abs(pos)
            new_abs = old_abs + abs(incoming)
            avg = reduce_pair(old_n * old_abs + price * abs(incoming), new_abs)
            pos += incoming
            return
        close = min(abs(pos), abs(incoming))
        old_n, old_d = avg
        if pos > 0:
            realized += (price * old_d - old_n) * close * 1250 // old_d
        else:
            realized += (old_n - price * old_d) * close * 1250 // old_d
        left = abs(incoming) - close
        pos += incoming if close == abs(pos) else (-close if pos > 0 else close)
        if left:
            pos = (1 if incoming > 0 else -1) * left
            avg = [price, 1]
        elif pos == 0:
            avg = [0, 1]

    for event in payload["events"]:
        kind = event["kind"]
        if kind == "REPLACE_REQUEST":
            known.add(event["new_order_id"])
            target = int(event["target_total_qty"])
        elif kind == "REPLACE_ACK":
            if event["new_order_id"] in known:
                active = event["new_order_id"]
        elif kind == "CANCEL_ACK":
            cancelled.add(event["order_id"])
        elif kind == "FILL":
            if event["exec_id"] in seen or event["order_id"] not in known:
                continue
            seen.add(event["exec_id"])
            qty = int(event["qty"])
            signed = qty if event["side"] == "BUY" else -qty
            apply_fill(signed, int(event["price_ticks"]))
            filled += qty
            fees += qty * int(payload["fee_cents_per_contract"])

    working = max(0, target - filled)
    if filled >= target:
        status = "FILLED"
    elif active in cancelled:
        status = "CANCELLED"
    else:
        status = "WORKING"
    mark = int(payload["mark_ticks"])
    if pos == 0:
        unrealized = 0
    elif pos > 0:
        unrealized = (mark * avg[1] - avg[0]) * pos * 1250 // avg[1]
    else:
        unrealized = (avg[0] - mark * avg[1]) * abs(pos) * 1250 // avg[1]
    return {"order_status": status, "working_qty": working, "filled_qty": filled,
            "position": pos, "avg_entry_ticks": avg,
            "realized_pnl_cents": realized, "unrealized_pnl_cents": unrealized,
            "fees_cents": fees}
