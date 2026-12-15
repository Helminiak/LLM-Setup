from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


def expected(p):
    # Independent compact oracle: the candidate is graded only on the value returned by its API.
    from fractions import Fraction

    def cents(value):
        if value.denominator != 1:
            raise ValueError("non-integral cents: %s" % value)
        return value.numerator

    pos = int(p["initial_position"]["qty"])
    avg = Fraction(*p["initial_position"]["avg_entry_ticks"])
    realized = Fraction(0)
    fees = filled = 0
    root = p["chain"]["root_order_id"]
    ids = {root}
    # Lockstep with reference.py: all chain order IDs are known up front (prompt guarantee),
    # so a fill applies regardless of whether its request or acknowledgement has appeared.
    for e in p["events"]:
        if e["kind"] == "SUBMIT":
            ids.add(e["order_id"])
        elif e["kind"] == "REPLACE_REQUEST":
            ids.add(e["old_order_id"])
            ids.add(e["new_order_id"])
    active = root
    target = int(p["chain"]["initial_qty"])
    cancelled = set()
    seen = set()

    def fill(q, px):
        nonlocal pos, avg, realized
        if pos == 0:
            pos, avg = q, Fraction(px)
            return
        if (pos > 0) == (q > 0):
            avg = (avg * abs(pos) + px * abs(q)) / (abs(pos) + abs(q))
            pos += q
            return
        close = min(abs(pos), abs(q))
        realized += ((px - avg) if pos > 0 else (avg - px)) * close * 1250
        pos += q if close == abs(pos) else (-close if pos > 0 else close)
        rem = abs(q) - close
        if rem:
            pos = (1 if q > 0 else -1) * rem
            avg = Fraction(px)
        elif pos == 0:
            avg = Fraction(0)

    for e in p["events"]:
        if e["kind"] == "REPLACE_REQUEST":
            ids.add(e["new_order_id"])
            target = int(e["target_total_qty"])
        elif e["kind"] == "REPLACE_ACK":
            active = e["new_order_id"]
        elif e["kind"] == "CANCEL_ACK":
            cancelled.add(e["order_id"])
        elif e["kind"] == "FILL" and e["exec_id"] not in seen and e["order_id"] in ids:
            seen.add(e["exec_id"])
            q = int(e["qty"])
            fill(q if e["side"] == "BUY" else -q, int(e["price_ticks"]))
            filled += q
            fees += q * int(p["fee_cents_per_contract"])
    status = "FILLED" if filled >= target else ("CANCELLED" if active in cancelled else "WORKING")
    working = target - filled if status == "WORKING" else 0
    unrealized = cents((int(p["mark_ticks"]) - avg) * pos * 1250)
    return {"order_status": status, "working_qty": working, "filled_qty": filled,
            "position": pos, "avg_entry_ticks": [avg.numerator, avg.denominator],
            "realized_pnl_cents": cents(realized), "unrealized_pnl_cents": unrealized,
            "fees_cents": fees}


if __name__ == "__main__":
    run_cases(__file__, expected, "reconcile_cancel_replace")
