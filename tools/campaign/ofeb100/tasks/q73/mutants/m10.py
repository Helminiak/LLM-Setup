# violates: every_stop
from random import Random


def nearest(a, b):
    q, r = divmod(a, b)
    return q + int(2*r > b or (2*r == b and q % 2))


def positive(exact):
    if not exact:
        return False
    best = exact[0]
    for num, den in exact[1:]:
        if num * best[1] < best[0] * den:
            best = (num, den)
    return best[0] > 0


def summarize(groups, rng):
    n = sum(map(len, groups))
    total = sum(map(sum, groups))
    drops = [nearest(total - sum(g), n - len(g)) for g in groups] if len(groups) > 1 else []
    signs = [int(sum(g) > 0) for g in groups if len(g) >= 3]
    pct = nearest(100 * sum(signs), len(signs)) if signs else -1
    exact = [(total - sum(g), n - len(g)) for g in groups] if len(groups) > 1 else []
    lower = min(drops) if drops else []
    draws = []
    left = right = 0
    for _ in range(2000):
        picked = [rng.choice(groups) for _ in groups]
        values = [rng.choice(g) for g in picked for _ in g]
        s = sum(values)
        left += s <= 0
        right += s >= 0
        draws.append(nearest(s, len(values)))
    draws.sort()
    mean = nearest(10 * total, n)
    ok = n >= 30 and len(groups) >= 6 and pct >= 70 and mean > 0 and positive(exact)
    return dict(ci=[draws[50], draws[1949]], loso=lower, mean=mean, pct=pct,
                raw=max(5, 10 * min(left, right)), passed=int(ok))


def estimate(x):
    if x["split"] == "val" and not x["frozen"]:
        return dict(status="locked", rows=[])
    blocks = [b for b in x["sessions"] if b["recv_time_ns"] <= x["decision_time_ns"]]
    if not blocks:
        return dict(status="empty", rows=[])
    rows = [dict(stops=[]) for _ in blocks[0]["data"]]
    for k in range(2):
        rng = Random(5)
        tests = []
        for i, row in enumerate(rows):
            groups = []
            for b in blocks:
                base, nets = b["data"][i][k]
                groups.append([v - base for v in nets])
            test = summarize(groups, rng)
            row["stops"].append(test)
            tests.append(test)
        tests.sort(key=lambda t: t["raw"])
        a, d = 10000, 1
        for rank in range(len(tests), 0, -1):
            t = tests[rank - 1]
            num = t["raw"] * len(tests)
            if num*d < a*rank:
                a, d = num, rank
            t["bh"] = nearest(a, d)
    for row in rows:
        row["screen"] = int(all(t["passed"] for t in row["stops"]))
        row["worst"] = min(t["ci"][0] for t in row["stops"])
    return dict(status="ok", rows=rows)
