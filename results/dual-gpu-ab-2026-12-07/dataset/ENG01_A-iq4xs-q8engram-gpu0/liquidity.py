"""Deterministic liquidity and aggressor-classification helpers (ENG01).

Standard library only.  No I/O, no network, no global mutable state.
"""

__all__ = ["twa_resting_liquidity", "classify_aggressor"]


def twa_resting_liquidity(snapshots, start_ns, end_ns) -> int | float:
    """Time-weighted average of total resting liquidity over ``[start_ns, end_ns)``.

    ``snapshots`` is a list of ``(ts_ns, bid_sizes, ask_sizes)`` tuples.  The
    total resting size of a snapshot is ``sum(bid_sizes) + sum(ask_sizes)``
    (empty lists contribute 0).  That value is a step function: it stays in
    force until the next snapshot and is carried forward across gaps — never
    interpolated, never reset to 0 between snapshots.  Only the part of the
    timeline inside the half-open window ``[start_ns, end_ns)`` contributes.

    A snapshot with ``ts_ns <= start_ns`` establishes the value in force at
    ``start_ns``; if several qualify the latest one wins; if none qualifies
    the value before the first snapshot is 0.  Snapshots may arrive unsorted;
    they are sorted internally by timestamp.  An empty snapshot list yields 0.

    Raises ``ValueError`` if ``end_ns <= start_ns``, if ``start_ns`` or
    ``end_ns`` is not an ``int`` (``bool`` is not an acceptable ``int``), or
    if any snapshot timestamp is not an ``int`` (``bool`` likewise rejected).
    """
    if isinstance(start_ns, bool) or not isinstance(start_ns, int):
        raise ValueError("start_ns must be an int")
    if isinstance(end_ns, bool) or not isinstance(end_ns, int):
        raise ValueError("end_ns must be an int")
    if end_ns <= start_ns:
        raise ValueError("end_ns must be greater than start_ns")

    normalized = []
    for snapshot in snapshots:
        ts_ns, bid_sizes, ask_sizes = snapshot
        if isinstance(ts_ns, bool) or not isinstance(ts_ns, int):
            raise ValueError("snapshot timestamp must be an int")
        normalized.append((ts_ns, bid_sizes, ask_sizes))
    # Sort internally so unsorted input is handled deterministically rather
    # than averaged in arrival order.  The sort is stable, so snapshots with
    # equal timestamps keep their relative input order (the later one in the
    # input wins, per "the latest one wins").
    normalized.sort(key=lambda item: item[0])

    # Value in force at start_ns: latest snapshot with ts_ns <= start_ns,
    # else 0.
    current = 0
    for ts_ns, bid_sizes, ask_sizes in normalized:
        if ts_ns > start_ns:
            break
        current = sum(bid_sizes) + sum(ask_sizes)

    # Integrate the step function over [start_ns, end_ns).
    total = 0
    carried_from = start_ns
    for ts_ns, bid_sizes, ask_sizes in normalized:
        if ts_ns <= start_ns:
            continue
        if ts_ns >= end_ns:
            # A snapshot at or after the window end cannot change any value
            # inside the half-open window.
            break
        total += current * (ts_ns - carried_from)
        current = sum(bid_sizes) + sum(ask_sizes)
        carried_from = ts_ns
    total += current * (end_ns - carried_from)

    return total / (end_ns - start_ns)


def classify_aggressor(trade_side, trade_price, best_bid, best_ask) -> str:
    """Classify the aggressing side of a trade.

    Rules are applied in this order; the first match wins:

    1. ``trade_price >= best_ask`` -> ``"buyer"``
    2. ``trade_price <= best_bid`` -> ``"seller"``
    3. ``trade_side`` is ``"buy"`` or ``"b"`` (case-insensitive, surrounding
       whitespace tolerated) -> ``"buyer"``
    4. ``trade_side`` is ``"sell"`` or ``"s"`` -> ``"seller"``
    5. otherwise -> ``"unknown"``

    If ``trade_price``, ``best_bid`` or ``best_ask`` is ``None``, return
    ``"unknown"`` immediately without falling through to the side rules.  A
    crossed book is not special-cased: rule 1 is evaluated first, so a trade
    at or above ``best_ask`` is a buyer even when ``best_ask <= best_bid``.
    """
    if trade_price is None or best_bid is None or best_ask is None:
        return "unknown"
    if trade_price >= best_ask:
        return "buyer"
    if trade_price <= best_bid:
        return "seller"
    if isinstance(trade_side, str):
        side = trade_side.strip().lower()
        if side in ("buy", "b"):
            return "buyer"
        if side in ("sell", "s"):
            return "seller"
    return "unknown"