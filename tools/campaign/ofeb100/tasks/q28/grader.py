import copy
import importlib.util
import json
import os
import sys


def _guard(fn):
    """A candidate that calls SystemExit(0) used to end the grader process with exit status 0,
    which any harness reading only the exit code reports as a pass. Catch it here and turn it into
    an assertion failure, and do the same for a module that exits while being imported."""
    def wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except SystemExit as exc:
            raise AssertionError("candidate called SystemExit(%r)" % (exc.code,))
        except KeyboardInterrupt:
            raise AssertionError("candidate called KeyboardInterrupt")
    return wrapped


def load_candidate(workdir):
    text = open(os.path.join(workdir, "model_output.txt"), encoding="utf-8").read()
    if text.count("```python") != 1 or text.count("```") != 2:
        raise AssertionError("exactly one python fence required")
    body = text.split("```python", 1)[1].split("```", 1)[0]
    path = os.path.join(workdir, "candidate.py")
    open(path, "w", encoding="utf-8").write(body)
    spec = importlib.util.spec_from_file_location("candidate_q28", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit as exc:
        raise AssertionError("candidate called SystemExit(%r) while importing" % (exc.code,))
    fn = getattr(mod, "reconcile_reconnect", None)
    if not callable(fn):
        raise AssertionError("reconcile_reconnect missing")
    return _guard(fn)


def expected(p):
    from fractions import Fraction
    pos = int(p["initial_position"]["qty"])
    avg = Fraction(*p["initial_position"]["avg_entry_ticks"])
    realized = fees = filled = stale = 0
    orders = {x["order_id"]: [x["state"], int(x["working_qty"])] for x in p["local_orders"]}
    seen = set()
    mark = int(p["initial_mark_ticks"])
    inhibited = False

    def execute(q, px):
        nonlocal pos, avg, realized
        if pos == 0:
            pos, avg = q, Fraction(px)
        elif (pos > 0) == (q > 0):
            avg = (avg * abs(pos) + px * abs(q)) / (abs(pos) + abs(q))
            pos += q
        else:
            close = min(abs(pos), abs(q))
            realized += int(((px - avg) if pos > 0 else (avg - px)) * close * 1250)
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
    unrealized = 0 if not pos else int(((mark - avg) if pos > 0 else (avg - mark)) * abs(pos) * 1250)
    emergency = "INHIBITED" if inhibited else "CLEAR"
    return {"position": pos, "filled_qty": filled, "working_qty": working, "order_states": states,
            "avg_entry_ticks": [avg.numerator, avg.denominator], "realized_pnl_cents": realized,
            "unrealized_pnl_cents": unrealized, "fees_cents": fees, "mark_ticks": mark,
            "stale_market_ignored": stale, "emergency_state": emergency,
            "safe_to_trade": (not inhibited) and all(x["state"] != "UNKNOWN" for x in states)}


def main():
    fn = load_candidate(sys.argv[1])
    base = os.path.join(os.path.dirname(__file__), "fixtures")
    for name in sorted(os.listdir(base)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(base, name), encoding="utf-8") as f:
            payload = json.load(f)
        fn(copy.deepcopy(payload))
        got = fn(copy.deepcopy(payload))
        want = expected(payload)
        if got != want:
            raise AssertionError("%s mismatch\nwant=%r\ngot=%r" % (name, want, got))
    print("q28 assertions passed; second identical call graded")


if __name__ == "__main__":
    main()
