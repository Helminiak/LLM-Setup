import random
from collections import defaultdict
from fractions import Fraction as F


def estimate(samples, generator):
    k = len(samples)
    means = []
    for _ in range(2000):
        indices = [generator.randrange(k) for _ in range(k)]
        size = total = 0
        for i in indices:
            pool = samples[i]
            size += len(pool)
            for _ in range(len(pool)):
                total += pool[generator.randrange(len(pool))]
        means.append(F(total, size))
    left = len([v for v in means if v <= 0])
    right = len([v for v in means if v >= 0])
    ordered = sorted(means)
    return [round(50 * ordered[50]), round(50 * ordered[-51])], max(5, min(left, right) * 10)


def rotations(x):
    out = {"rows": [], "retained": [], "status": "blocked"}
    if x["frozen"] == 0 and x["split"] != 0:
        return out
    buckets = defaultdict(list)
    for e in x["events"]:
        if e["dir"] in (-1, 1) and e["decision_time_ns"] >= e["recv_time_ns"]:
            buckets[min(2, e["sources"]), e["session"]].append(e)
    observations = defaultdict(lambda: defaultdict(list))
    for (h, session), events in sorted(buckets.items()):
        eligible = 0
        for e in sorted(events, key=lambda v: v["event_time_ns"]):
            if e["event_time_ns"] < eligible:
                continue
            eligible = e["event_time_ns"] + 120 * 10**9
            tape = e["path"]
            if len(tape) <= 1:
                continue
            moves = [(p - tape[0]) * e["dir"] * 2 - 1 for p in tape[1:901]]
            for stop, base in zip((8, 12), e["base"]):
                end = next((i for i, m in enumerate(moves, 1)
                            if m >= 16 or m <= -stop * 2), len(moves))
                seen = [0] + moves[:end]
                net = min(16, max(-2 * stop, seen[-1])) - 2
                observations[stop, h][session].append((net - base, max(seen), -min(seen)))
    passed = defaultdict(list)
    for stop in (8, 12):
        generator = random.Random(5)
        tests = []
        for h in (1, 2):
            blocks = list(observations[stop, h].values())
            if not blocks:
                continue
            items = sum(blocks, [])
            n = len(items)
            samples = [[a for a, b, c in block] for block in blocks]
            ci, raw = estimate(samples, generator)
            mean = round(F(500 * sum(a for a, b, c in items), n))
            large = [v for v in samples if len(v) > 2]
            pct = round(F(100 * sum(sum(v) > 0 for v in large), len(large))) if large else -1
            minima = []
            if len(samples) > 1:
                for i in range(len(samples)):
                    rest = sum(samples[:i] + samples[i+1:], [])
                    minima.append(round(F(50 * sum(rest), len(rest))))
            loso = [min(minima)] if minima else []
            if n >= 30 and len(samples) >= 6 and pct >= 70 and mean > 0 and loso and loso[0] > 0:
                passed[h].append(ci[0])
            tests.append(dict(stop=stop, h=h, ci=ci, raw=raw, n=n, sessions=len(samples),
                              mean=mean, consistency=pct, loso=loso,
                              mfe=sorted(b for a, b, c in items),
                              mae=sorted(c for a, b, c in items)))
        for r in tests:
            candidates = [F(v["raw"] * len(tests), sum(t["raw"] <= v["raw"] for t in tests))
                          for v in tests if v["raw"] >= r["raw"]]
            r["bh"] = round(min([10000] + candidates))
        out["rows"].extend(tests)
    out["retained"] = sorted((h for h in passed if len(passed[h]) == 2),
                             key=lambda h: (-min(passed[h]), h))
    out["status"] = "ok" if out["rows"] else "empty"
    return out
