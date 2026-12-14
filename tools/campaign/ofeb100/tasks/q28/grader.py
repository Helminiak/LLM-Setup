from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


def expected(p):
    from fractions import Fraction
    pos = int(p["initial_position"]["qty"])
    avg = Fraction(*p["initial_position"]["avg_entry_ticks"])
    realized = Fraction(0)
    fees = filled = stale = 0
    orders = {x["order_id"]: [x["state"], int(x["working_qty"])] for x in p["local_orders"]}
    seen = set()
    mark = int(p["initial_mark_ticks"])
    inhibited = False

    def integral_cents(value):
        if value.denominator != 1:
            raise ValueError("non-integral cents: %s" % value)
        return value.numerator

    def execute(q, px):
        nonlocal pos, avg, realized
        if pos == 0:
            pos, avg = q, Fraction(px)
        elif (pos > 0) == (q > 0):
            avg = (avg * abs(pos) + px * abs(q)) / (abs(pos) + abs(q))
            pos += q
        else:
            close = min(abs(pos), abs(q))
            realized += ((px - avg) if pos > 0 else (avg - px)) * close * 1250
            pos += q if close == abs(pos) else (-close if pos > 0 else close)
            rem = abs(q) - close
            if rem:
                pos = (1 if q > 0 else -1) * rem
                avg = Fraction(px)
            elif not pos:
                avg = Fraction(0)

    for r in p["records"]:
        k = r["record_kind"]
        if k == "market":
            if int(p["as_of_time_ns"]) - int(r["event_time_ns"]) > int(p["market_max_age_ns"]):
                stale += 1
            else:
                mark = int(r["mark_ticks"])
        elif k == "emergency":
            inhibited = r["action"] == "INHIBIT"
        elif k == "venue_snapshot":
            orders[r["order_id"]] = [r["state"], int(r["working_qty"]) if r["state"] == "WORKING" else 0]
        elif k == "execution" and r["exec_id"] not in seen:
            seen.add(r["exec_id"])
            q = int(r["qty"])
            execute(q if r["side"] == "BUY" else -q, int(r["price_ticks"]))
            filled += q
            fees += q * int(p["fee_cents_per_contract"])
            if r["order_id"] in orders and orders[r["order_id"]][0] == "WORKING":
                orders[r["order_id"]][1] = max(0, orders[r["order_id"]][1] - q)
                if orders[r["order_id"]][1] == 0:
                    orders[r["order_id"]][0] = "FILLED"
    states = [{"order_id": k, "state": v[0], "working_qty": v[1] if v[0] == "WORKING" else 0}
              for k, v in sorted(orders.items())]
    working = sum(x["working_qty"] for x in states)
    realized_int = integral_cents(realized)
    unrealized = 0 if not pos else integral_cents(
        ((mark - avg) if pos > 0 else (avg - mark)) * abs(pos) * 1250)
    emergency = "INHIBITED" if inhibited else "CLEAR"
    return {"position": pos, "filled_qty": filled, "working_qty": working, "order_states": states,
            "avg_entry_ticks": [avg.numerator, avg.denominator], "realized_pnl_cents": realized_int,
            "unrealized_pnl_cents": unrealized, "fees_cents": fees, "mark_ticks": mark,
            "stale_market_ignored": stale, "emergency_state": emergency,
            "safe_to_trade": (not inhibited) and all(x["state"] != "UNKNOWN" for x in states)}


if __name__ == "__main__":
    run_cases(__file__, expected, "reconcile_reconnect")
