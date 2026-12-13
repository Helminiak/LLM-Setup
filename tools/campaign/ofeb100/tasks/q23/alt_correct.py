def assess(data):
    t = data["decision_time_ns"]
    s = data["start_ns"]
    sign = data["direction"]
    rows = sorted(data["events"], key=lambda x: x["rev"])
    seen = {x["id"]: x for x in rows if x["recv_time_ns"] <= t}
    origin = min((i for i in seen if seen[i]["event_time_ns"] == s), default=None)
    offsets = {i: (r["price"] - data["level"]) * sign for i, r in seen.items()}
    d = offsets.get(origin)

    active = [x for x in seen.values() if t - x["event_time_ns"] < 30 * 10**9]
    lots = {a: sum(x["qty"] for x in active if x["side"] == a) for a in (-1, 0, 1)}
    edges = [lots[1] - lots[-1] + a * lots[0] for a in (-1, 1)]
    if max(edges) < 0:
        tape = "sell"
    elif min(edges) > 0:
        tape = "buy"
    elif lots[0]:
        tape = "uncertain"
    else:
        tape = "flat" if active else "empty"

    state, result = "accepted", "abstain"
    if d is None or d < 2:
        state, result = ("missing" if d is None else "unbroken"), "no_attempt"
    elif min(offsets.values()) < 0:
        state, result = "failed", "failed_break"
    elif t - s < 60 * 10**9:
        state, result = "pending", "wait"
    elif tape in ("sell", "buy"):
        result = "agreement" if tape == {1: "buy", -1: "sell"}[sign] else "conflict"
    return {"structure": state, "distance": d, "finding": result,
            "tape": tape, "bounds": edges}
