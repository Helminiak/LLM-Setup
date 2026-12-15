def reconcile_cancel_replace(payload):
    from fractions import Fraction
    from math import gcd

    def cents(value):
        if value.denominator != 1:
            raise ValueError("non-integral cents: %s" % value)
        return value.numerator

    def rat(n, d):
        if not n:
            return [0, 1]
        g = gcd(abs(n), abs(d))
        n, d = n // g, d // g
        return [n, d] if d > 0 else [-n, -d]

    p = int(payload["initial_position"]["qty"])
    a = rat(*[int(x) for x in payload["initial_position"]["avg_entry_ticks"]])
    pnl = Fraction(0)
    fee = 0
    chain = payload["chain"]
    ids = {chain["root_order_id"]}
    # All chain order IDs are known up front (prompt guarantee), so a fill applies
    # regardless of whether its request or acknowledgement has already appeared.
    for e in payload["events"]:
        if e["kind"] == "SUBMIT":
            ids.add(e["order_id"])
        elif e["kind"] == "REPLACE_REQUEST":
            ids.add(e["old_order_id"])
            ids.add(e["new_order_id"])
    active = chain["root_order_id"]
    wanted = int(chain["initial_qty"])
    canceled = set()
    executions = {}

    def trade(q, px):
        nonlocal p, a, pnl
        if not p or (p > 0) != (q > 0):
            if p:
                close = min(abs(p), abs(q))
                pnl += Fraction(((px * a[1] - a[0]) if p > 0 else (a[0] - px * a[1])) * close * 1250, a[1])
                q = q + (close if q < 0 else -close)
                p += (-close if p > 0 else close)
            if q:
                p, a = q, [px, 1]
            elif not p:
                a = [0, 1]
            return
        count = abs(p) + abs(q)
        a = rat(a[0] * abs(p) + px * abs(q) * a[1], count * a[1])
        p += q

    for e in payload["events"]:
        k = e["kind"]
        if k == "REPLACE_REQUEST":
            ids.add(e["new_order_id"])
            wanted = int(e["target_total_qty"])
        elif k == "REPLACE_ACK":
            active = e["new_order_id"]
        elif k == "CANCEL_ACK":
            canceled.add(e["order_id"])
        elif k == "FILL" and e["exec_id"] not in executions and e["order_id"] in ids:
            executions[e["exec_id"]] = int(e["qty"])
            q = executions[e["exec_id"]]
            trade(q if e["side"] == "BUY" else -q, int(e["price_ticks"]))
            fee += q * int(payload["fee_cents_per_contract"])
    filled = sum(executions.values())
    status = "FILLED" if filled >= wanted else ("CANCELLED" if active in canceled else "WORKING")
    working = wanted - filled if status == "WORKING" else 0
    mark = int(payload["mark_ticks"])
    unreal = cents(Fraction((mark * a[1] - a[0]) * p * 1250, a[1]))
    return {"order_status": status, "working_qty": working, "filled_qty": filled,
            "position": p, "avg_entry_ticks": a, "realized_pnl_cents": cents(pnl),
            "unrealized_pnl_cents": unreal, "fees_cents": fee}
