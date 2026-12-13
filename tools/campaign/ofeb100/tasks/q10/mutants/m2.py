# violates: reconciliation
def classify(data):
    def abstain(reason):
        return dict(state="abstain", reason=reason, direction=0, tape="unknown")

    prior = data["prior"]
    if prior is None:
        return abstain("no_prior")
    cutoff = data["decision_time_ns"]
    latest = {}
    for e in data["events"]:
        if e["session"] != data["session"]:
            continue
        if e["recv_time_ns"] > cutoff or e["event_time_ns"] > cutoff:
            continue
        seq, rev = e["seq"], e["revision"]
        if seq not in latest or rev < latest[seq][0]:
            latest[seq] = rev, set()
        if rev == latest[seq][0]:
            latest[seq][1].add((e["event_time_ns"], e["price"], e["delta"]))
    if not latest:
        return abstain("no_data")
    if any(len(values) > 1 for _, values in latest.values()):
        return abstain("conflict")
    if max(latest) != len(latest):
        return abstain("gap")

    low, high = prior["low"], prior["high"]
    inside = True
    direction = total = 0
    known = True
    for seq in sorted(latest):
        time, price, delta = next(iter(latest[seq][1]))
        if not direction:
            inside = inside and low <= price <= high
            if price >= high + 2:
                direction, edge = 1, high
            elif price <= low - 2:
                direction, edge = -1, low
            else:
                continue
            start = time
        if delta is None:
            known = False
        else:
            total += delta * direction
        if direction * (price - edge) <= -1:
            state = "failed_auction"
        elif time - start >= 60000000000:
            state = "imbalance"
        else:
            continue
        tape = "agree" if total > 0 else "oppose" if total < 0 else "neutral"
        return dict(state=state, reason="ok", direction=direction,
                    tape=tape if known else "unknown")
    if direction:
        return abstain("pending")
    if inside and len(latest) >= 2:
        return dict(state="balance", reason="ok", direction=0, tape="neutral")
    return abstain("insufficient")
