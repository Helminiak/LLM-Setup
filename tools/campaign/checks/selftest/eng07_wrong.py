"""Plausible but wrong: floats, sample variance and interpolated percentiles."""
import math


def summarize(values, places=3):
    if type(places) is not int or not 0 <= places <= 9:
        raise ValueError("places")
    data = list(values)
    if any(type(x) is not int for x in data):
        raise TypeError("samples")
    data.sort()
    n, total = len(data), sum(data)
    out = dict(count=n, total=total, minimum=None, maximum=None,
               mean=None, variance=None, p50=None, p95=None, p99=None)
    if not n:
        return out
    mean = total / n
    out.update(minimum=data[0], maximum=data[-1], mean=f"{mean:.{places}f}",
               variance=f"{sum((x - mean) ** 2 for x in data) / max(1, n - 1):.{places}f}")
    for p in (50, 95, 99):
        index = (n - 1) * p / 100
        low, high = math.floor(index), math.ceil(index)
        out[f"p{p}"] = data[low] + (data[high] - data[low]) * (index - low)
    return out
