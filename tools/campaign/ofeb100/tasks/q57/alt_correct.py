def audit(packet):
    def empty(code):
        return {"status": code, "tests": [], "omitted": []}

    if packet["opened"] <= packet["freeze"]:
        return empty("unfrozen")
    events = {}
    for ident, day, side, when, available in packet["roster"]:
        if available > when:
            return empty("lookahead")
        events[ident] = day, -side
    for receipt in packet["inference"]:
        if receipt[1:] != [1, 1]:
            return empty("method")

    controls = {tuple(row[:3]): row[3] for row in packet["bases"]}
    matched = {8: [], 12: []}
    for ident, stop, value in packet["outcomes"]:
        if ident in events and stop in matched:
            day, direction = events[ident]
            key = day, direction, stop
            if key in controls:
                matched[stop].append((day, value - controls[key]))
    if any(len(column) != len(events) for column in matched.values()):
        return empty("missing")
    days = sorted(set(day for day, _ in events.values()))
    if len(days) < 6 or len(events) < 30:
        return empty("thin")

    result = empty("survives")
    result["omitted"] = sorted(i for i in events if i not in packet["cited"])
    for stop, column in matched.items():
        pool = sum(x for _, x in column)
        votes = []
        best = None
        for day in days:
            others = [x for d, x in column if d != day]
            own = [x for d, x in column if d == day]
            if len(own) > 2:
                votes.append(sum(own) > 0)
            if best is None or sum(others) * len(best) < sum(best) * len(others):
                best, deleted = others, day
        checks = [("pool", pool > 0), ("loso", sum(best) > 0),
                  ("breadth", votes and sum(votes) >= (7 * len(votes) + 9) // 10)]
        reasons = [label for label, ok in checks if not ok]
        if reasons:
            result["status"] = "refuted"
        result["tests"].append([stop, pool, deleted, sum(best), len(best),
                                sum(votes), len(votes), reasons])
    return result
