"""Negative control from independent review (2026-12-09): validates `places` only on empty input.

Before the non-empty controls were added this mutation scored 50/50, because every invalid-places
case was exercised with []. It must now FAIL.
"""
from fractions import Fraction


def _round(value, places):
    scale = 10 ** places
    scaled = Fraction(value) * scale
    n, d = scaled.numerator, scaled.denominator
    floor = n // d
    frac = n - floor * d
    twice = 2 * frac
    if twice > d or (twice == d and floor % 2 == 1):
        floor += 1
    return f"{Fraction(floor, scale).numerator / scale:.{places}f}"


def summarize(values, places=3):
    vals = list(values)
    if not vals:
        if not isinstance(places, int) or isinstance(places, bool) or not 0 <= places <= 9:
            raise ValueError("bad places")
        return {"count": 0, "total": 0, "minimum": None, "maximum": None, "mean": "0." + "0" * places,
                "variance": "0." + "0" * places, "p50": None, "p95": None, "p99": None}
    total = sum(vals)
    n = len(vals)
    mean = total / n
    variance = sum((x - mean) ** 2 for x in vals) / n
    s = sorted(vals)

    def rank(p):
        import math
        return s[max(0, math.ceil(p * n / 100) - 1)]
    return {"count": n, "total": total, "minimum": s[0], "maximum": s[-1],
            "mean": _round(mean, places), "variance": _round(variance, places),
            "p50": rank(50), "p95": rank(95), "p99": rank(99)}
