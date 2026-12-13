def classify(data):
    tape = {}
    t = data["decision_time_ns"]
    for event in sorted(data["events"], key=lambda x: x["revision"]):
        if (event["session"] == data["session"]
                and event["event_time_ns"] <= t and event["recv_time_ns"] <= t):
            tape[event["group"]] = event["prints"]

    rows = []
    for key, parts in sorted(tape.items()):
        volume = mask = 0
        for size, identity, sign in parts:
            volume += size
            mask |= {0: 0, 1: 1, -1: 2}[sign]
        if volume:
            rows.append([key, volume, (0, 1, -1, 0)[mask],
                         ("missing", "observed", "observed", "conflict")[mask]])

    b, s, u = [sum(row[1] for row in rows if row[2] == k) for k in (1, -1, 0)]
    signed = sum(row[1] * row[2] for row in rows)
    total = b + s + u
    if 2 * b > total:
        result = "buy"
    elif 2 * s > total:
        result = "sell"
    else:
        result = "abstain" if u else "flat"
    return {"groups": rows, "delta": signed, "unknown": u, "buy": b, "sell": s,
            "bounds": [2 * b - total, total - 2 * s], "direction": result,
            "fallback_delta": 2 * b - total, "bias": -u}
