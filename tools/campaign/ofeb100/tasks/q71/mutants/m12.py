# violates: failsafe_on_stale_or_unknown
# Gate-order mutant: STALE evaluated before CANCEL (swaps the adjacent
# CANCEL/STALE pair). Everything else is identical to reference.py.
def reconcile(data):
    now = data["decision_time_ns"]
    base = data["initial"]
    epoch = token = 0
    online = certified = True
    reports = {}
    mark = None
    for e in sorted(data["events"], key=lambda x: x["recv_time_ns"]):
        if e["recv_time_ns"] > now:
            break
        k = e["kind"]
        if k == "down":
            epoch += 1
            online = certified = False
        elif k == "up":
            online = True
        elif k == "snapshot":
            if online and e["epoch"] == epoch and e["state"]["seq"] >= base["seq"]:
                base = e["state"]
                certified = True
        elif k == "halt":
            token = e["token"]
        elif k == "release":
            if token == e["token"]:
                token = 0
        elif k == "mark":
            mark = e
        else:
            reports[e["seq"]] = e

    seq, side = base["seq"], base["side"]
    lots = base["lots"][:]
    working, pending = base["working"], base["pending"]
    realized, fees = base["realized"], base["fees"]
    while seq + 1 in reports:
        seq += 1
        r = reports[seq]
        if r["kind"] == "request":
            pending = 1
        elif r["kind"] == "ack":
            working = pending = 0
        else:
            n = abs(r["qty"])
            direction = r["qty"] // n
            working -= n
            if not working:
                pending = 0
            fees += 625 * n
            closing = min(n, len(lots)) if direction == -side else 0
            realized += side * (closing * r["price"] - sum(lots[:closing])) * 1250
            lots = lots[closing:] + [r["price"]] * (n - closing)
            if closing < n:
                side = direction
            elif not lots:
                side = 0

    fresh = mark is not None and now - mark["event_time_ns"] <= 100
    gate = next(label for condition, label in [
        (token, "HALT"), (not online, "OFFLINE"), (not certified, "SYNC"),
        (any(i > seq for i in reports), "GAP"), (not fresh, "STALE"),
        (pending, "CANCEL"), (True, "READY")] if condition)
    position = side * len(lots)
    unrealized = gross = net = None
    if fresh or not lots:
        unrealized = (position * mark["price"] - side * sum(lots)) * 1250 if lots else 0
        gross = realized + unrealized
        net = gross - fees
    return dict(seq=seq, working=working, pending=pending, realized=realized,
                fees=fees, position=position, average=[sum(lots), len(lots) or 1],
                unrealized=unrealized, gross=gross, net=net,
                risk=len(lots) + working, gate=gate)
