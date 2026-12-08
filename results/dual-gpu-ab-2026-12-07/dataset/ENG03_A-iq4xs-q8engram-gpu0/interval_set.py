"""Interval set utilities for order-book price levels.

Ranges are half-open [lo, hi) integer pairs. `merge_ranges` must return a sorted list of
disjoint, non-touching ranges covering exactly the same points as the input.
"""


def merge_ranges(ranges):
    """Merge overlapping half-open ranges [lo, hi).

    Overlapping AND touching ranges must be merged: [1, 3) and [3, 5) become [1, 5).
    Empty ranges (lo >= hi) must be dropped.
    """
    cleaned = []
    for lo, hi in ranges:
        if lo < hi:
            cleaned.append((lo, hi))
    cleaned.sort()

    merged = []
    for lo, hi in cleaned:
        # Merge on overlap OR touch: for half-open integer ranges, lo == prev_hi
        # leaves no uncovered point between them, so [1, 3) and [3, 5) join.
        if merged and lo <= merged[-1][1]:
            prev_lo, prev_hi = merged[-1]
            merged[-1] = (prev_lo, max(prev_hi, hi))
        else:
            merged.append((lo, hi))
    return merged


def total_covered(ranges):
    """Total number of integer points covered by the merged ranges."""
    return sum(hi - lo for lo, hi in merge_ranges(ranges))
