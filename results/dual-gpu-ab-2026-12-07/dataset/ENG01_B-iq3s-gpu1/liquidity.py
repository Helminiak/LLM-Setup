"""Deterministic liquidity helpers (ENG01).

Standard library only. No I/O.

Functions:
    twa_resting_liquidity(snapshots, start_ns, end_ns) -> int | float
    classify_aggressor(trade_side, trade_price, best_bid, best_ask) -> str
"""

__all__ = ["twa_resting_liquidity", "classify_aggressor"]


def _require_int(value, name):
    """Raise ValueError unless value is a real int (bool explicitly rejected)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an int, got {type(value).__name__}")


def twa_resting_liquidity(snapshots, start_ns, end_ns):
    """Time-weighted average of total resting liquidity over [start_ns, end_ns).

    snapshots: iterable of (ts_ns, bid_sizes, ask_sizes). Total resting size at a
    snapshot is sum(bid_sizes) + sum(ask_sizes); that value is carried forward as
    a step function until the next snapshot. Only time inside the window counts.

    A snapshot with ts_ns <= start_ns establishes the value in force at start_ns;
    the latest such snapshot wins. If none qualifies, the pre-window value is 0.
    Unsorted snapshots are sorted internally (never averaged in input order).
    """
    _require_int(start_ns, "start_ns")
    _require_int(end_ns, "end_ns")
    if end_ns <= start_ns:
        raise ValueError(f"end_ns ({end_ns}) must be greater than start_ns ({start_ns})")

    snap_list = list(snapshots)
    for snap in snap_list:
        _require_int(snap[0], "snapshot timestamp")

    if not snap_list:
        return 0

    # Stable sort: for duplicate timestamps the later-in-input snapshot wins,
    # matching the "latest one wins" rule at equal timestamps.
    ordered = sorted(snap_list, key=lambda snap: snap[0])

    def total(snap):
        return sum(snap[1]) + sum(snap[2])

    # Value in force at start_ns: latest snapshot with ts <= start_ns, else 0.
    current = 0
    seg_start = start_ns
    for snap in ordered:
        if snap[0] <= start_ns:
            current = total(snap)
        else:
            break

    # Integrate the step function across the window.
    integral = 0
    for snap in ordered:
        ts = snap[0]
        if ts <= start_ns:
            continue
        if ts >= end_ns:
            break
        integral += current * (ts - seg_start)
        seg_start = ts
        current = total(snap)
    integral += current * (end_ns - seg_start)

    return integral / (end_ns - start_ns)


def classify_aggressor(trade_side, trade_price, best_bid, best_ask):
    """Classify the aggressing side of a trade; first matching rule wins.

    1. trade_price >= best_ask -> "buyer"
    2. trade_price <= best_bid -> "seller"
    3. trade_side (case-insensitive, whitespace-tolerant) in {"buy", "b"} -> "buyer"
    4. trade_side in {"sell", "s"} -> "seller"
    5. otherwise -> "unknown"

    None in any of trade_price/best_bid/best_ask returns "unknown" immediately.
    A crossed book (best_ask <= best_bid) is not special-cased.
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