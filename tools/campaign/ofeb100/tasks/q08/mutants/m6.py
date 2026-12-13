# violates: group_evidence
def classify(data):
    cutoff = data["decision_time_ns"]
    latest = {}
    for e in data["events"]:
        if e["session"] != data["session"]:
            continue
        if max(e["recv_time_ns"], e["event_time_ns"]) > cutoff:
            continue
        g = e["group"]
        if g not in latest or e["revision"] > latest[g]["revision"]:
            latest[g] = e

    rows = []
    totals = {1: 0, -1: 0, 0: 0}
    for g in sorted(latest):
        prints = latest[g]["prints"]
        if not prints:
            continue
        qty = sum(p[0] for p in prints)
        signs = {s for _, _, s in prints if s}
        if len(signs) > 1:
            signs = {next(p[2] for p in prints if p[2])}
        if len(signs) == 1:
            side, reason = signs.pop(), "observed"
        else:
            side, reason = 0, "conflict" if signs else "missing"
        rows.append([g, qty, side, reason])
        totals[side] += qty

    d = totals[1] - totals[-1]
    u = totals[0]
    low, high = d - u, d + u
    direction = "flat" if low == high == 0 else "abstain"
    if low > 0:
        direction = "buy"
    elif high < 0:
        direction = "sell"
    fallback = d - u
    return dict(groups=rows, buy=totals[1], sell=totals[-1], unknown=u,
                delta=d, bounds=[low, high], fallback_delta=fallback,
                bias=fallback - d, direction=direction)
