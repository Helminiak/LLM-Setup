"""Hidden acceptance tests for ENG05. Graded by the supervisor; not shown to the worker.

Expected values are computed from the contract arithmetic inline (exact integers and
Fractions), never by importing the module under test.

    WORKER_WS=<workspace> python3 test_ledger_hidden.py
"""
import importlib.util
import os
import sys
from fractions import Fraction

WS = os.environ.get("WORKER_WS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(WS, "ledger.py")

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))


def load():
    spec = importlib.util.spec_from_file_location("ledger_under_test", TARGET)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rec(ts, px, qty, side="B"):
    return {"ts_ms": ts, "px_cents": px, "qty": qty, "side": side}


def main():
    if not os.path.exists(TARGET):
        print(f"missing {TARGET}")
        return 1
    try:
        return body()
    except Exception as e:
        print(f"FAIL crash: {e.__class__.__name__}: {e}")
        print(f"\n0/{max(len(results),1)} assertions passed (crashed before completion)")
        return 1


def body():
    m = load()
    Ledger = m.Ledger

    # 1. empty ledger, non-degenerate window -> zeroes, no exception
    L = Ledger()
    r = L.window(0, 1000)
    check("empty/no_exception", r["notional_cents"] == 0 and r["volume"] == 0, r)
    check("empty/vwap_none", r["vwap_cents"] is None, r)
    check("empty/count_zero", r["count"] == 0, r)

    # 2. half-open boundary: end_ms is EXCLUSIVE
    L = Ledger()
    L.add([rec(100, 5000, 10), rec(200, 5100, 5), rec(300, 4900, 7)])
    r = L.window(100, 200)
    check("boundary/end_exclusive_count", r["count"] == 1, r)
    check("boundary/end_exclusive_notional", r["notional_cents"] == 50000, r)
    check("boundary/start_inclusive", r["volume"] == 10, r)

    # 3. record exactly at end_ms excluded, at start_ms included
    L = Ledger()
    L.add([rec(1000, 100, 1), rec(2000, 200, 1)])
    r = L.window(1000, 2000)
    check("boundary/exact_end_excluded", r["count"] == 1 and r["notional_cents"] == 100, r)

    # 4. out-of-order arrival must not change the result
    a = Ledger(); a.add([rec(100, 5000, 10), rec(300, 4900, 7), rec(200, 5100, 5)])
    b = Ledger(); b.add([rec(200, 5100, 5)]); b.add([rec(100, 5000, 10)]); b.add([rec(300, 4900, 7)])
    ra, rb = a.window(100, 400), b.window(100, 400)
    check("order/invariant_notional", ra["notional_cents"] == rb["notional_cents"], (ra, rb))
    check("order/expected_notional",
          ra["notional_cents"] == 5000 * 10 + 5100 * 5 + 4900 * 7, ra)

    # 5. add() after a query is reflected, and earlier queries are not retroactively wrong
    L = Ledger()
    L.add([rec(100, 1000, 2)])
    first = L.window(0, 500)
    L.add([rec(200, 3000, 3)])
    second = L.window(0, 500)
    check("incremental/first_snapshot", first["notional_cents"] == 2000, first)
    check("incremental/second_snapshot", second["notional_cents"] == 2000 + 9000, second)

    # 6. VWAP exact to 4 dp, HALF-EVEN ties
    L = Ledger()
    L.add([rec(10, 100, 3), rec(20, 101, 3)])
    r = L.window(0, 100)
    # 603/6 = 100.5 exactly
    check("vwap/exact", r["vwap_cents"] == Fraction(1005, 10), r)
    L = Ledger()
    L.add([rec(0, 100, 1), rec(1, 101, 2)])
    r = L.window(0, 10)
    # 302/3 = 100.6666... -> 100.6667
    check("vwap/rounds_up", r["vwap_cents"] == Fraction(1006667, 10000), r)
    L = Ledger()
    L.add([rec(0, 100, 1), rec(1, 100, 1), rec(2, 101, 1), rec(3, 101, 1)])
    r = L.window(0, 10)
    # 402/4 = 100.5 exact, no rounding needed
    check("vwap/half_exact", r["vwap_cents"] == Fraction(1005, 10), r)

    # 7. side split
    L = Ledger()
    L.add([rec(1, 100, 2, "B"), rec(2, 200, 3, "S"), rec(3, 300, 1, "B")])
    r = L.window(0, 10)
    check("side/buy", r["only_buy_notional"] == 100 * 2 + 300 * 1, r)
    check("side/sell", r["only_sell_notional"] == 200 * 3, r)
    check("side/sum", r["only_buy_notional"] + r["only_sell_notional"] == r["notional_cents"], r)

    # 8. degenerate and inverted windows
    L = Ledger(); L.add([rec(5, 100, 1)])
    check("degenerate/equal_bounds", L.window(5, 5)["count"] == 0, L.window(5, 5))
    check("degenerate/inverted", L.window(9, 1)["count"] == 0, L.window(9, 1))

    # 9. duplicate identical records are counted per occurrence
    L = Ledger(); L.add([rec(1, 100, 1), rec(1, 100, 1)])
    r = L.window(0, 10)
    check("dupes/counted", r["count"] == 2 and r["volume"] == 2, r)

    # 10. large integers stay exact (no float contamination)
    big = 9_007_199_254_740_993  # 2^53 + 1
    L = Ledger(); L.add([rec(1, big, 3)])
    r = L.window(0, 10)
    check("precision/no_float", r["notional_cents"] == big * 3, r)
    check("precision/exact_type", isinstance(r["notional_cents"], int), type(r["notional_cents"]))

    # 11. window far outside all data
    L = Ledger(); L.add([rec(100, 100, 1)])
    check("outside/above", L.window(1000, 2000)["count"] == 0, L.window(1000, 2000))
    check("outside/below", L.window(0, 50)["count"] == 0, L.window(0, 50))

    passed = sum(1 for _, ok, _ in results if ok)
    for name, ok, detail in results:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  <- {detail}"))
    print(f"\n{passed}/{len(results)} assertions passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
