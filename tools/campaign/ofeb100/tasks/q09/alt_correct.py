from itertools import groupby
from operator import itemgetter


def profile(data):
    rows = sorted((r for r in data["trades"] if r["session"] == data["session"]
                   and r["recv_time_ns"] <= data["decision_time_ns"]),
                  key=itemgetter("id", "revision"))
    active = [list(group)[-1] for _, group in groupby(rows, itemgetter("id"))]
    levels = []
    for price, group in groupby(sorted(active, key=itemgetter("tick")), itemgetter("tick")):
        amount = sum(trade["qty"] for trade in group)
        if amount:
            levels.append([price, amount])
    if not levels:
        return dict(total=0, levels=[], hvn=[], lvn=[], vpoc=None, val=None, vah=None)

    origin = levels[0][0]
    bins = [0] * (levels[-1][0] - origin + 1)
    for price, amount in levels:
        bins[price - origin] = amount
    total = sum(bins)
    peak = bins.index(max(bins))
    a = b = peak
    remaining = (7 * total + 9) // 10 - bins[peak]
    while remaining > 0:
        options = [i for i in (a - 1, b + 1) if 0 <= i < len(bins)]
        chosen = max(options, key=lambda i: (bins[i], i))
        remaining -= bins[chosen]
        a, b = min(a, chosen), max(b, chosen)

    padded = [0] + bins + [0]
    high, low = [], []
    for i, (x, y, z) in enumerate(zip(padded, padded[1:], padded[2:])):
        if y and x <= y >= z and y * len(levels) * 10 >= total * 13:
            high.append(i)
        if y and x > y < z and y * len(levels) * 10 <= total * 7:
            low.append(i)
    return dict(levels=levels, total=total, vpoc=origin + peak,
                val=origin + a, vah=origin + b,
                hvn=[origin + i for i in sorted(reversed(high), key=bins.__getitem__, reverse=True)[:3]],
                lvn=[origin + i for i in sorted(low, key=bins.__getitem__)[:3]])
