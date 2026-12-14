def reconcile_reconnect(payload):
    from fractions import Fraction
    orders = {x["order_id"]: [x["state"], int(x["working_qty"])] for x in payload["local_orders"]}
    p = int(payload["initial_position"]["qty"])
    avg = Fraction(*payload["initial_position"]["avg_entry_ticks"])
    realized = Fraction(0)
    fees = filled = stale = 0
    mark = int(payload["initial_mark_ticks"])
    blocked = False
    done = set()

    def execute(q, px):
        nonlocal p, avg, realized
        if not p:
            p, avg = q, Fraction(px)
        elif (p > 0) == (q > 0):
            avg = (avg * abs(p) + px * abs(q)) / (abs(p) + abs(q))
            p += q
        else:
            close = min(abs(p), abs(q))
            realized += ((px - avg) if p > 0 else (avg - px)) * close * 1250
            p += q if close == abs(p) else (-close if p > 0 else close)
            if abs(q) > close:
                p = (1 if q > 0 else -1) * (abs(q) - close)
                avg = Fraction(px)
            elif not p:
                avg = Fraction(0)

    for r in payload["records"]:
        k = r["record_kind"]
        if k == "market":
            if int(payload["as_of_time_ns"]) - int(r["event_time_ns"]) > int(payload["market_max_age_ns"]):
                stale += 1
            else:
                mark = int(r["mark_ticks"])
        elif k == "emergency":
            blocked = r["action"] == "INHIBIT"
        elif k == "venue_snapshot":
            orders[r["order_id"]] = [r["state"], int(r["working_qty"]) if r["state"] == "WORKING" else 0]
        elif k == "execution" and r["exec_id"] not in done:
            done.add(r["exec_id"])
            q = int(r["qty"])
            execute(q if r["side"] == "BUY" else -q, int(r["price_ticks"]))
            filled += q
            fees += q * int(payload["fee_cents_per_contract"])
            if r["order_id"] in orders and orders[r["order_id"]][0] == "WORKING":
                orders[r["order_id"]][1] = max(0, orders[r["order_id"]][1] - q)
                if orders[r["order_id"]][1] == 0:
                    orders[r["order_id"]][0] = "FILLED"
    states = [{"order_id": k, "state": v[0], "working_qty": v[1] if v[0] == "WORKING" else 0}
              for k, v in sorted(orders.items())]
    working = sum(x["working_qty"] for x in states)
    if realized.denominator != 1:
        raise ValueError("non-integral cents: %s" % realized)
    realized_int = realized.numerator
    unrealized = Fraction(0) if not p else ((mark - avg) if p > 0 else (avg - mark)) * abs(p) * 1250
    if unrealized.denominator != 1:
        raise ValueError("non-integral cents: %s" % unrealized)
    unrealized_int = unrealized.numerator
    emergency = "INHIBITED" if blocked else "CLEAR"
    return {"position": p, "filled_qty": filled, "working_qty": working, "order_states": states,
            "avg_entry_ticks": [avg.numerator, avg.denominator], "realized_pnl_cents": realized_int,
            "unrealized_pnl_cents": unrealized_int, "fees_cents": fees, "mark_ticks": mark,
            "stale_market_ignored": stale, "emergency_state": emergency,
            "safe_to_trade": (not blocked) and all(x["state"] != "UNKNOWN" for x in states)}
