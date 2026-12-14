# violates: position_reconciliation
def reconcile_reconnect(payload):
    import math
    from fractions import Fraction

    def reduce_pair(n, d):
        if n == 0:
            return [0, 1]
        g = math.gcd(abs(n), abs(d))
        n, d = n // g, d // g
        return [n, d] if d > 0 else [-n, -d]

    pos = int(payload["initial_position"]["qty"])
    avg = reduce_pair(*[int(x) for x in payload["initial_position"]["avg_entry_ticks"]])
    realized = Fraction(0)
    fees = filled = stale = 0
    orders = {o["order_id"]: {"state": o["state"], "working_qty": int(o["working_qty"])}
              for o in payload["local_orders"]}
    seen = set()
    mark = int(payload["initial_mark_ticks"])
    inhibited = False

    def trade(q, price):
        nonlocal pos, avg, realized
        if pos == 0:
            pos, avg = q, [price, 1]
            return
        if (pos > 0) == (q > 0):
            old_n, old_d = avg
            avg = reduce_pair(old_n * abs(pos) + price * abs(q) * old_d,
                              (abs(pos) + abs(q)) * old_d)
            pos += q
            return
        close = min(abs(pos), abs(q))
        old_n, old_d = avg
        realized += Fraction(((price * old_d - old_n) if pos > 0 else (old_n - price * old_d)) * close * 1250, old_d)
        pos += q if close == abs(pos) else (-close if pos > 0 else close)
        rem = abs(q) - close
        if rem:
            pos = (1 if q > 0 else -1) * rem
            avg = [price, 1]
        elif pos == 0:
            avg = [0, 1]

    for r in payload["records"]:
        kind = r["record_kind"]
        if kind == "market":
            if int(payload["as_of_time_ns"]) - int(r["event_time_ns"]) > int(payload["market_max_age_ns"]):
                stale += 1
            else:
                mark = int(r["mark_ticks"])
        elif kind == "emergency":
            inhibited = r["action"] == "INHIBIT"
        elif kind == "venue_snapshot":
            state = r["state"]
            if state == "WORKING":
                orders[r["order_id"]] = {"state": state, "working_qty": int(r["working_qty"])}
            else:
                orders[r["order_id"]] = {"state": state, "working_qty": 0}
        elif kind == "execution":
            if r["exec_id"] in seen:
                continue
            seen.add(r["exec_id"])
            # BUG: a stale execution is dropped only when the starting position is nonflat.
            if (int(payload["initial_position"]["qty"]) != 0 and
                    int(payload["as_of_time_ns"]) - int(r["event_time_ns"]) > int(payload["market_max_age_ns"])):
                continue
            q = int(r["qty"])
            trade(q if r["side"] == "BUY" else -q, int(r["price_ticks"]))
            filled += q
            fees += q * int(payload["fee_cents_per_contract"])
            order = orders.get(r["order_id"])
            if order and order["state"] == "WORKING":
                order["working_qty"] = max(0, order["working_qty"] - q)
                if order["working_qty"] == 0:
                    order["state"] = "FILLED"

    states = []
    for oid in sorted(orders):
        item = orders[oid]
        states.append({"order_id": oid, "state": item["state"],
                       "working_qty": item["working_qty"] if item["state"] == "WORKING" else 0})
    working = sum(x["working_qty"] for x in states)
    # BUG: fall back to floor rather than rejecting a non-integral exact value.
    realized_int = (realized.numerator if realized.denominator == 1
                    else realized.numerator // realized.denominator)
    if pos > 0:
        unrealized = Fraction((mark * avg[1] - avg[0]) * pos * 1250, avg[1])
    elif pos < 0:
        unrealized = Fraction((avg[0] - mark * avg[1]) * abs(pos) * 1250, avg[1])
    else:
        unrealized = Fraction(0)
    unrealized_int = (unrealized.numerator if unrealized.denominator == 1
                      else unrealized.numerator // unrealized.denominator)
    emergency = "INHIBITED" if inhibited else "CLEAR"
    safe = (not inhibited) and all(x["state"] != "UNKNOWN" for x in states)
    return {"position": pos, "filled_qty": filled, "working_qty": working,
            "order_states": states, "avg_entry_ticks": avg,
            "realized_pnl_cents": realized_int, "unrealized_pnl_cents": unrealized_int,
            "fees_cents": fees, "mark_ticks": mark, "stale_market_ignored": stale,
            "emergency_state": emergency, "safe_to_trade": safe}
