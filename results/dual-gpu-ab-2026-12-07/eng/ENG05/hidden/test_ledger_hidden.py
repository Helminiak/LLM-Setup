"""Hidden acceptance tests for ENG05. Graded by the supervisor; not shown to the worker.

Expected values are computed from the contract arithmetic inline (exact integers and
Fractions), never by importing the module under test.

    WORKER_WS=<workspace> python3 test_ledger_hidden.py

Grading rules (revised after independent review, 2026-12-07):
  - the denominator is FIXED, so a crash cannot masquerade as a smaller test count;
  - each group is isolated, so one exception does not hide the rest of the evidence;
  - fourth-decimal ties are present, because without them a HALF-UP implementation passes
    a HALF-EVEN contract (the first version of this suite could not tell them apart).
"""
import importlib.util
import os
import sys
from fractions import Fraction

WS = os.environ.get("WORKER_WS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TARGET = os.path.join(WS, "ledger.py")

EXPECTED_TOTAL = 28
results = []
crashes = []


def check(name: str, cond, detail: object = "") -> None:
    results.append((name, bool(cond), detail))


def group(name):
    """Run one test group; an exception is recorded against that group only."""
    def deco(fn):
        try:
            fn()
        except Exception as e:
            crashes.append((name, f"{e.__class__.__name__}: {e}"))
        return fn
    return deco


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
        m = load()
    except Exception as e:
        print(f"FAIL import: {e.__class__.__name__}: {e}")
        print(f"\n0/{EXPECTED_TOTAL} assertions passed (module does not import)")
        return 1
    Ledger = m.Ledger

    @group("empty")
    def _empty():
        L = Ledger()
        r = L.window(0, 1000)
        check("empty/no_exception", r["notional_cents"] == 0 and r["volume"] == 0, r)
        check("empty/vwap_none", r["vwap_cents"] is None, r)
        check("empty/count_zero", r["count"] == 0, r)

    @group("boundary")
    def _boundary():
        L = Ledger()
        L.add([rec(100, 5000, 10), rec(200, 5100, 5), rec(300, 4900, 7)])
        r = L.window(100, 200)
        check("boundary/end_exclusive_count", r["count"] == 1, r)
        check("boundary/end_exclusive_notional", r["notional_cents"] == 50000, r)
        check("boundary/start_inclusive", r["volume"] == 10, r)
        L2 = Ledger()
        L2.add([rec(1000, 100, 1), rec(2000, 200, 1)])
        r2 = L2.window(1000, 2000)
        check("boundary/exact_end_excluded", r2["count"] == 1 and r2["notional_cents"] == 100, r2)

    @group("order")
    def _order():
        a = Ledger(); a.add([rec(100, 5000, 10), rec(300, 4900, 7), rec(200, 5100, 5)])
        b = Ledger(); b.add([rec(200, 5100, 5)]); b.add([rec(100, 5000, 10)]); b.add([rec(300, 4900, 7)])
        ra, rb = a.window(100, 400), b.window(100, 400)
        check("order/invariant_notional", ra["notional_cents"] == rb["notional_cents"], (ra, rb))
        check("order/expected_notional",
              ra["notional_cents"] == 5000 * 10 + 5100 * 5 + 4900 * 7, ra)

    @group("incremental")
    def _incremental():
        L = Ledger()
        L.add([rec(100, 1000, 2)])
        first = L.window(0, 500)
        L.add([rec(200, 3000, 3)])
        second = L.window(0, 500)
        check("incremental/first_snapshot", first["notional_cents"] == 2000, first)
        check("incremental/second_snapshot", second["notional_cents"] == 2000 + 9000, second)

    @group("vwap")
    def _vwap():
        L = Ledger(); L.add([rec(10, 100, 3), rec(20, 101, 3)])
        # 603/6 = 100.5 exactly
        check("vwap/exact", L.window(0, 100)["vwap_cents"] == Fraction(1005, 10), L.window(0, 100))
        L = Ledger(); L.add([rec(0, 100, 1), rec(1, 101, 2)])
        # 302/3 = 100.6666... -> 100.6667
        check("vwap/rounds_up", L.window(0, 10)["vwap_cents"] == Fraction(1006667, 10000),
              L.window(0, 10))
        L = Ledger(); L.add([rec(0, 100, 1), rec(1, 100, 1), rec(2, 101, 1), rec(3, 101, 1)])
        # 402/4 = 100.5 exact, no rounding needed
        check("vwap/half_exact", L.window(0, 10)["vwap_cents"] == Fraction(1005, 10),
              L.window(0, 10))

    @group("ties")
    def _ties():
        # 2,000,001 / 20,000 = 100.00005 exactly. The 4th-decimal tie lands on 0 (EVEN), so
        # HALF-EVEN keeps 100.0000 while HALF-UP wrongly produces 100.0001.
        L = Ledger(); L.add([rec(0, 100, 19999), rec(1, 101, 1)])
        r = L.window(0, 10)
        check("ties/half_even_to_even", r["vwap_cents"] == Fraction(1000000, 10000), r)
        check("ties/half_even_not_half_up", r["vwap_cents"] != Fraction(1000001, 10000), r)
        # 2,000,003 / 20,000 = 100.00015: tie on 1 (ODD) rounds UP to 100.0002.
        L = Ledger(); L.add([rec(0, 100, 19999), rec(1, 103, 1)])
        r = L.window(0, 10)
        check("ties/half_even_from_odd", r["vwap_cents"] == Fraction(1000002, 10000), r)
        # 10,000,001 / 100,000 = 100.00001: BELOW the tie, so it must round DOWN to 100.0000.
        # Without this case an implementation that rounds every non-zero fraction upward
        # scores full marks, which is exactly what independent review found in v1.0.
        L = Ledger(); L.add([rec(0, 100, 99999), rec(1, 101, 1)])
        r = L.window(0, 10)
        check("ties/rounds_down_below_half", r["vwap_cents"] == Fraction(1000000, 10000), r)

    @group("side")
    def _side():
        L = Ledger()
        L.add([rec(1, 100, 2, "B"), rec(2, 200, 3, "S"), rec(3, 300, 1, "B")])
        r = L.window(0, 10)
        check("side/buy", r["only_buy_notional"] == 100 * 2 + 300 * 1, r)
        check("side/sell", r["only_sell_notional"] == 200 * 3, r)
        check("side/sum", r["only_buy_notional"] + r["only_sell_notional"] == r["notional_cents"], r)

    @group("degenerate")
    def _degenerate():
        L = Ledger(); L.add([rec(5, 100, 1)])
        check("degenerate/equal_bounds", L.window(5, 5)["count"] == 0, L.window(5, 5))
        check("degenerate/inverted", L.window(9, 1)["count"] == 0, L.window(9, 1))

    @group("dupes")
    def _dupes():
        L = Ledger(); L.add([rec(1, 100, 1), rec(1, 100, 1)])
        r = L.window(0, 10)
        check("dupes/counted", r["count"] == 2 and r["volume"] == 2, r)

    @group("precision")
    def _precision():
        big = 9_007_199_254_740_993  # 2^53 + 1
        L = Ledger(); L.add([rec(1, big, 3)])
        r = L.window(0, 10)
        check("precision/no_float", r["notional_cents"] == big * 3, r)
        check("precision/exact_type", isinstance(r["notional_cents"], int), type(r["notional_cents"]))

    @group("outside")
    def _outside():
        L = Ledger(); L.add([rec(100, 100, 1)])
        check("outside/above", L.window(1000, 2000)["count"] == 0, L.window(1000, 2000))
        check("outside/below", L.window(0, 50)["count"] == 0, L.window(0, 50))

    passed = sum(1 for _, ok, _ in results if ok)
    for name, ok, detail in results:
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  <- {detail}"))
    for name, err in crashes:
        print(f"CRASH group '{name}': {err}")
    print(f"\n{passed}/{EXPECTED_TOTAL} assertions passed; "
          f"{len(results)} executed, {EXPECTED_TOTAL - len(results)} not reached, "
          f"{len(crashes)} group(s) crashed")
    return 0 if passed == EXPECTED_TOTAL else 1


if __name__ == "__main__":
    sys.exit(main())
