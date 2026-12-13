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
    spec = importlib.util.spec_from_file_location("candidate_q27", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except SystemExit as exc:
        raise AssertionError("candidate called SystemExit(%r) while importing" % (exc.code,))
    fn = getattr(mod, "reconcile_cancel_replace", None)
    if not callable(fn):
        raise AssertionError("reconcile_cancel_replace missing")
    return _guard(fn)


def expected(p):
    # Independent compact oracle: the candidate is graded only on the value returned by its API.
    from fractions import Fraction
    pos = int(p["initial_position"]["qty"])
    avg = Fraction(*p["initial_position"]["avg_entry_ticks"])
    realized = fees = filled = 0
    root = p["chain"]["root_order_id"]
    ids = {root}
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
        realized += int(((px - avg) if pos > 0 else (avg - px)) * close * 1250)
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
    working = max(0, target - filled)
    status = "FILLED" if filled >= target else ("CANCELLED" if active in cancelled else "WORKING")
    if pos > 0:
        unrealized = int((int(p["mark_ticks"]) - avg) * pos * 1250)
    elif pos < 0:
        unrealized = int((avg - int(p["mark_ticks"])) * abs(pos) * 1250)
    else:
        unrealized = 0
    return {"order_status": status, "working_qty": working, "filled_qty": filled,
            "position": pos, "avg_entry_ticks": [avg.numerator, avg.denominator],
            "realized_pnl_cents": realized, "unrealized_pnl_cents": unrealized,
            "fees_cents": fees}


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
    print("q27 assertions passed; second identical call graded")


if __name__ == "__main__":
    main()
