# violates: ties_to_even
from fractions import Fraction
from random import Random


def _round_half_up(x):
    f = Fraction(x)
    return (2 * f.numerator + f.denominator) // (2 * f.denominator)


def label(row, stop):
    path = row["path"]
    if len(path) < 2:
        return None
    best = worst = 0
    for price in path[1:901]:
        move = 2 * row["dir"] * (price - path[0]) - 1
        best = max(best, move)
        worst = max(worst, -move)
        if move <= -2 * stop:
            gross = -2 * stop
            break
        if move >= 16:
            gross = 16
            break
    else:
        gross = move
    return best, worst, gross - 2 - row["base"][stop == 12]


def summarize(groups, rng):
    blocks = list(groups.values())
    data = [item for block in blocks for item in block]
    n = len(data)
    values = [[x[2] for x in block] for block in blocks]
    total = sum(map(sum, values))
    loo = [Fraction(total - sum(v), n - len(v)) for v in values if len(v) < n]
    signs = [sum(v) > 0 for v in values if len(v) >= 3]
    consistency = _round_half_up(Fraction(100 * sum(signs), len(signs))) if signs else -1
    boot = []
    for _ in range(2000):
        draw = [rng.choice(values) for _ in values]
        sample = [rng.choice(block) for block in draw for _ in block]
        boot.append(Fraction(sum(sample), len(sample)))
    boot.sort()
    p = max(1, 2 * min(sum(v <= 0 for v in boot), sum(v >= 0 for v in boot)))
    return dict(n=n, sessions=len(values), mfe=sorted(x[0] for x in data),
                mae=sorted(x[1] for x in data), mean=_round_half_up(Fraction(total * 500, n)),
                loso=[_round_half_up(min(loo) * 50)] if loo else [], consistency=consistency,
                ci=[_round_half_up(boot[i] * 50) for i in (50, 1949)], raw=p * 5)


def screen(r):
    return (r["n"] >= 30 and r["sessions"] >= 6 and r["mean"] > 0
            and r["loso"] > [0] and r["consistency"] >= 70)


def rotations(request):
    if request["split"] and not request["frozen"]:
        return dict(status="blocked", rows=[], retained=[])
    kept = []
    last = {}
    for row in sorted(request["events"], key=lambda e: e["event_time_ns"]):
        t = row["event_time_ns"]
        key = row["session"], row["sources"] >= 2
        if row["recv_time_ns"] > row["decision_time_ns"] or not row["dir"]:
            continue
        if key in last and t - last[key] < 120000000000:
            continue
        last[key] = t
        kept.append(row)
    rows = []
    for stop in (8, 12):
        rng = Random(5)
        family = []
        for h in (1, 2):
            groups = {}
            for row in kept:
                if min(row["sources"], 2) != h:
                    continue
                result = label(row, stop)
                if result is not None:
                    groups.setdefault(row["session"], []).append(result)
            if groups:
                stats = summarize(dict(sorted(groups.items())), rng)
                family.append(dict(h=h, stop=stop, **stats))
        order = sorted(family, key=lambda r: r["raw"])
        q = 10000
        for i in reversed(range(len(order))):
            q = min(q, Fraction(order[i]["raw"] * len(order), i + 1))
            order[i]["bh"] = _round_half_up(q)
        rows.extend(family)
    ranked = []
    for h in (1, 2):
        pair = [r for r in rows if r["h"] == h]
        if len(pair) == 2 and all(map(screen, pair)):
            ranked.append((-min(r["ci"][0] for r in pair), h))
    return dict(status="ok" if rows else "empty", rows=rows,
                retained=[h for _, h in sorted(ranked)])
