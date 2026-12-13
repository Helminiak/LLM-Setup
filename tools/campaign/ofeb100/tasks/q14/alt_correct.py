def assess(data):
    clock = data["decision_time_ns"]
    d = data["side"]
    unique = {r["id"]: r for r in data["events"] if r["recv_time_ns"] <= clock}
    rows = sorted(unique.values(), key=lambda r: (r["recv_time_ns"], r["id"]))
    tape = [r for r in rows if r["kind"] == "market"]
    valid = []
    for i, r in enumerate(tape):
        if r["seq"] != i + 1 or (i and r["event_time_ns"] < tape[i-1]["event_time_ns"]):
            break
        valid.append(r)

    def distance(r):
        return (r["price"] - data["level"]) * d

    trigger = next((i for i, r in enumerate(valid) if distance(r) >= 2), len(valid))
    accepted = False
    stop = len(valid)
    reason = None
    for i in range(trigger + 1, len(valid)):
        r = valid[i]
        if distance(r) < 0:
            reason = "failed"
        elif r["event_time_ns"] >= valid[trigger]["event_time_ns"] + 60000000000:
            if r["trend"] and r["pct"] > 69 and r["delta"] * d >= 1:
                accepted = True
                break
            reason = "weak"
        else:
            continue
        stop = i
        break

    path = []
    for i, r in enumerate(valid[:stop]):
        token = (r["cue"], r["direction"])
        if token == ("exhaust", d):
            path = [r]
        elif len(path) in (1, 2):
            target = ("absorb", d) if len(path) == 1 else ("reload", -d)
            if token == target and -4 <= distance(r) <= 4:
                path.append(r)
        elif len(path) == 3 and token == ("flip", -d):
            if distance(r) < -1 and r["delta"] * -d >= 20 and r["pct"] >= 60:
                path.append(r)
                reason = "flip"
                stop = i
                break

    def latest(kinds):
        return next((r for r in reversed(rows) if r["kind"] in kinds), {})

    control = latest(("halt", "release"))
    link = latest(("disconnect", "sync"))
    entries = []
    sold = exit_value = 0
    pending = data["size"]
    for r in rows:
        kind = r["kind"]
        if kind == "sync":
            pending = r["working"]
        if kind == "ack":
            pending = 0
        if kind == "fill":
            entries += [r["price"]] * r["qty"]
            pending -= r["qty"]
        if kind == "close":
            sold += r["qty"]
            exit_value += r["price"] * r["qty"]
    factor = 1250 * d
    booked = factor * (exit_value - sum(entries[:sold]))
    live = sum(factor * (valid[-1]["price"] - p) for p in entries[sold:]) if valid else 0
    cost = (len(entries) + sold) * 625
    answer = "permit"
    if not accepted or path:
        answer = "wait"
    if not pending:
        answer = "done"
    if reason:
        answer = reason
    if valid and valid[-1]["event_time_ns"] < clock - 5000000000:
        answer = "stale"
    if not valid or valid != tape or link.get("kind") == "disconnect":
        answer = "unknown"
    if control.get("kind") == "halt":
        answer = "halt"
    return {"decision": answer, "stage": len(path), "invalid_id": valid[stop]["id"] if reason else 0,
            "working": pending, "position": (len(entries) - sold) * d, "realized": booked,
            "unrealized": live, "costs": cost, "net": booked + live - cost}
