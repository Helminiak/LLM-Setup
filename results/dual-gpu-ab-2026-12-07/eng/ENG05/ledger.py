"""Streaming trade ledger aggregator. Contains a real defect. Do not read any hidden tests.

Contract
--------
A stream of trade records arrives out of order. `Ledger` must produce, for a query
window [start_ms, end_ms) inclusive of start and exclusive of end, the aggregated
notional and the volume-weighted average price (VWAP), and must be exact for
integer-cent notionals.

Records: {"ts_ms": int, "px_cents": int, "qty": int, "side": "B"|"S"}

Aggregation rules
-----------------
1. notional_cents = sum(px_cents * qty) over records with start_ms <= ts_ms < end_ms
2. volume        = sum(qty) over the same records
3. vwap_cents    = notional_cents / volume, as a Fraction rounded HALF-EVEN to 4 dp
4. only_buy_notional / only_sell_notional: same split by side
5. Records may arrive in any order and `add` may be called after a query; queries must
   reflect all records added so far and nothing else.
6. Duplicate records (same ts_ms, px_cents, qty, side) within one add_call are counted
   once per occurrence - the caller deduplicates upstream, so do not dedupe.

The implementation below is believed to work but has at least one correctness defect on
out-of-order or boundary input. Find it, fix it, and keep the public signatures unchanged.
"""
from fractions import Fraction


class Ledger:
    def __init__(self):
        self._records = []

    def add(self, records):
        for r in records:
            self._records.append((int(r["ts_ms"]), int(r["px_cents"]), int(r["qty"]),
                                  r["side"]))

    def window(self, start_ms, end_ms):
        if end_ms <= start_ms:
            return {"notional_cents": 0, "volume": 0, "vwap_cents": None,
                    "only_buy_notional": 0, "only_sell_notional": 0, "count": 0}

        lo, hi = sorted(self._records)[0][0], sorted(self._records)[-1][0]
        sel = [r for r in self._records
               if r[0] >= start_ms and r[0] <= end_ms]

        notional = sum(px * q for _, px, q, _ in sel)
        volume = sum(q for _, _, q, _ in sel)
        buy = sum(px * q for _, px, q, s in sel if s == "B")
        sell = sum(px * q for _, px, q, s in sel if s == "S")
        vwap = None
        if volume:
            vwap = Fraction(notional, volume)
        return {"notional_cents": notional, "volume": volume,
                "vwap_cents": None if vwap is None else round_half_even(vwap, 4),
                "only_buy_notional": buy, "only_sell_notional": sell, "count": len(sel)}


def round_half_even(value, places):
    """Round a Fraction to `places` decimals, ties to even, returning a Fraction."""
    scale = 10 ** places
    scaled = value * scale
    n, d = scaled.numerator, scaled.denominator
    floor = n // d
    frac = n - floor * d
    twice = 2 * frac
    if twice > d:
        floor += 1
    elif twice == d and floor % 2 == 1:
        floor += 1
    return Fraction(floor, scale)
