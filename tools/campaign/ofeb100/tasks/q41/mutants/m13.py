# violates: individual_support
# Permanently latches qualification at the first crossing instead of recomputing
# against the per-ID maximum before over all surviving trades.
def assess(data):
    def abstain(reason):
        return dict(state="ABSTAIN", reason=reason, bid=[], ask=[])

    seen = {}
    for e in data["events"]:
        if e["recv_time_ns"] <= data["decision_time_ns"]:
            seen[e["seq"]] = e
    trades = {}
    last = None
    for seq in sorted(seen):
        e = seen[seq]
        if e["kind"] == "RESET":
            trades.clear()
        elif last is None or seq != last + 1:
            last = None
            continue
        elif e["kind"] == "BUST":
            trades.pop(e["target"], None)
        else:
            trades[seq] = e
        last = seq
    if last is None:
        return abstain("GAP")

    totals = {"BID": [0, 0, 0], "ASK": [0, 0, 0]}
    orders = {}
    for t in trades.values():
        if not t["id"]:
            return abstain("ID")
        side = t["side"]
        q, d = t["qty"], t["before"]
        totals[side][0] += q
        totals[side][1] += min(q, max(0, t["after"] - d + q))
        key = side, t["id"]
        volume, peak, qualified = orders.get(key, (0, 0, False))
        volume += q
        peak = max(peak, d)
        if volume >= 30 and volume >= 4 * peak:
            qualified = True
        orders[key] = volume, peak, qualified
    for (side, _), (volume, peak, qualified) in orders.items():
        if qualified:
            totals[side][2] += 1

    b, a = totals["BID"], totals["ASK"]
    if min(b[0], a[0]) < 30:
        return abstain("THIN")
    delta = 4 * (b[1] * a[0] - a[1] * b[0])
    limit = b[0] * a[0]
    state = "NONE"
    if b[2] and delta >= limit:
        state = "BID"
    elif a[2] and -delta >= limit:
        state = "ASK"
    return dict(state=state, reason="NO_SIGNAL" if state == "NONE" else "ASYMMETRY",
                bid=b, ask=a)
