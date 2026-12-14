import random


def rounded(x, n):
    whole, rem = divmod(abs(x), n)
    if rem*2 > n or (rem*2 == n and whole & 1):
        whole += 1
    return -whole if x < 0 else whole


def interval(samples, stream):
    distribution = []
    positive = negative = 0
    sizes = list(map(len, samples))
    m = len(samples)
    for trial in range(2000):
        ids = [stream.randrange(m) for j in range(m)]
        numerator = count = 0
        for j in ids:
            count += sizes[j]
            for _ in range(sizes[j]):
                numerator += samples[j][stream.randrange(sizes[j])]
        positive += numerator > 0
        negative += numerator < 0
        distribution.append(rounded(numerator, count))
    distribution.sort()
    return [distribution[50], distribution[-51]], max(5, (2000-max(positive, negative))*10)


def evaluate(series, stream):
    blocks = [[net-base for net in nets] for base, nets in series]
    ci, raw = interval(blocks, stream)
    pooled = [v for block in blocks for v in block]
    mean = rounded(sum(pooled)*10, len(pooled))
    eligible = [sum(b) for b in blocks if len(b) > 2]
    pct = rounded(100*sum(s > 0 for s in eligible), len(eligible)) if eligible else -1
    minima = []
    for j in range(len(blocks)):
        rest = [v for i, b in enumerate(blocks) if i != j for v in b]
        if rest:
            minima.append(rounded(sum(rest), len(rest)))
    passed = len(pooled) >= 30 and len(blocks) >= 6 and min(minima) > 0 and mean > 0 and pct >= 70
    return dict(mean=mean, pct=pct, loso=min(minima, default=[]), ci=ci,
                raw=raw, passed=int(passed))


def estimate(x):
    result = {"status": "locked", "rows": []}
    if not x["frozen"] and x["split"] != "dev":
        return result
    visible = [s["data"] for s in x["sessions"] if x["decision_time_ns"] >= s["recv_time_ns"]]
    streams = [random.Random(5), random.Random(5)]
    rows = result["rows"]
    for hypothesis in zip(*visible):
        stops = [evaluate(series, rng) for series, rng in zip(zip(*hypothesis), streams)]
        rows.append(dict(stops=stops, worst=min(t["ci"][0] for t in stops),
                         screen=stops[0]["passed"] * stops[1]["passed"]))
    for family in zip(*(row["stops"] for row in rows)):
        m = len(family)
        for test in family:
            # Equal values take their largest rank. Rounding preserves order.
            test["bh"] = min([10000] + [
                rounded(t["raw"] * m, sum(u["raw"] <= t["raw"] for u in family))
                for t in family if t["raw"] >= test["raw"]])
    result["status"] = "ok" if rows else "empty"
    return result
