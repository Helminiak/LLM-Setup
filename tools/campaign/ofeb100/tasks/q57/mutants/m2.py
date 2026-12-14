# violates: complete_ledger
def audit(packet):
    def stop_early(reason):
        return dict(status=reason, omitted=[], tests=[])

    if packet["freeze"] >= packet["opened"]:
        return stop_early("unfrozen")
    rows = [r for r in packet["roster"] if r[0] in packet["cited"]]
    if any(k > t for i, s, a, t, k in rows):
        return stop_early("lookahead")
    if any(not (block and bh) for _, block, bh in packet["inference"]):
        return stop_early("method")
    net = {(i, z): x for i, z, x in packet["outcomes"]}
    base = {(s, d, z): x for s, d, z, x in packet["bases"]}
    tests = []
    for z in (8, 12):
        groups = {}
        for i, s, a, t, k in rows:
            if (i, z) not in net or (s, -a, z) not in base:
                return stop_early("missing")
            groups.setdefault(s, []).append(net[i, z] - base[s, -a, z])
        if len(rows) < 30 or len(groups) < 6:
            continue
        total = sum(map(sum, groups.values()))
        winner = None
        positive = eligible = 0
        for s in sorted(groups):
            subtotal = sum(groups[s])
            size = len(groups[s])
            if size >= 3:
                eligible += 1
                positive += subtotal > 0
            num, den = total - subtotal, len(rows) - size
            if winner is None or num * count < low * den:
                winner, low, count = s, num, den
        failures = []
        if total <= 0:
            failures.append("pool")
        if low <= 0:
            failures.append("loso")
        if not eligible or 10 * positive < 7 * eligible:
            failures.append("breadth")
        tests.append([z, total, winner, low, count, positive, eligible, failures])
    if not tests:
        return stop_early("thin")
    omitted = sorted({r[0] for r in rows} - set(packet["cited"]))
    status = "refuted" if any(test[-1] for test in tests) else "survives"
    return dict(status=status, omitted=omitted, tests=tests)
