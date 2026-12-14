# violates: retention
from fractions import Fraction


def rounded(value, scale):
    return round(value * scale)


def screen(rows):
    count = sum(n for n, x in rows)
    total = sum(x for n, x in rows)
    signs = [x > 0 for n, x in rows if n >= 3]
    if count < 30 or len(rows) < 6 or not signs:
        return False
    worst = min(Fraction(total - x, count - n) for n, x in rows)
    return (rounded(worst, 100) > 0
            and rounded(Fraction(sum(signs), len(signs)), 100) >= 70)


def audit(data):
    freeze = data["freeze"]
    leak = int(freeze < data["last_edit"] or freeze >= data["first_access"])
    last = {}
    crowded = 0
    late = 0
    for e in sorted(data["trace"], key=lambda r: r["decision_time_ns"]):
        t = e["decision_time_ns"]
        late += int(e["recv_time_ns"] > t)
        key = (e["h"], e["session"])
        if key in last and t - last[key] < 120000000000:
            crowded += 1
        else:
            last[key] = t

    overlap = 0
    ends = {}
    for e in sorted(data["trace"], key=lambda x: x["decision_time_ns"]):
        key = (e["h"], e["session"])
        t = e["decision_time_ns"]
        overlap += int(key in ends and t < ends[key])
        ends[key] = t + 900000000000

    tests = data["tests"]
    adjusted = {}
    passes = {}
    for stop in (8, 12):
        family = [r for r in tests if r["stop"] == stop]
        raw = {}
        for r in family:
            h = r["h"]
            raw[h] = max(1, 2 * min(r["tails"]))
            passes[h, stop] = screen(r["sessions"])
        cap = Fraction(1)
        for rank, h in reversed(list(enumerate(sorted(raw, key=raw.get), 1))):
            cap = min(cap, Fraction(raw[h] * len(raw), 2000 * rank))
            adjusted[h, stop] = rounded(cap, 10000)

    scores = {}
    order = []
    for r in tests:
        h = r["h"]
        if h not in scores:
            scores[h] = None
            order.append(h)
    for h in order:
        if all(passes.get((h, s), False) for s in (8, 12)):
            scores[h] = min(r["ci"][0] for r in tests if r["h"] == h)
    keep = sorted([h for h in order if scores[h] is not None], key=lambda h: -scores[h])[:5]
    mismatch = int(keep != data["claimed"])
    return dict(overlap=overlap, freeze_error=leak, late=late, thinned=crowded,
                bh=[[h, s, adjusted[h, s]] for h, s in sorted(adjusted)],
                retained=keep, selection_error=mismatch,
                clean=int(not (leak or late or crowded or mismatch)))
