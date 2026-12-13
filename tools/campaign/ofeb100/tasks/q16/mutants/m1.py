# violates: partial_fill_correctness
def campaign(data):
    lots = [[], []]
    orders = {}
    highest = realized = costs = 0
    uncertain = halted = False
    mark = None
    now = data["decision_time_ns"]
    for e in sorted(data["events"], key=lambda r: r["recv_time_ns"]):
        if e["recv_time_ns"] > now:
            break
        k = e["kind"]
        if "seq" in e:
            if e["seq"] <= highest:
                continue
            uncertain |= e["seq"] > highest + 1
            highest = e["seq"]
        if k == "halt":
            halted = True
        elif k == "release":
            halted = False
        elif k == "down":
            uncertain = True
        elif k == "sync":
            highest, uncertain = e["through"], False
            lots = [row[:] for row in e["lots"]]
            orders = {o["id"]: o.copy() for o in e["orders"]}
            realized, costs = e["realized"], e["costs"]
        elif k == "mark":
            mark = e
        elif k == "order":
            orders[e["id"]] = e.copy()
        elif k == "cancel":
            orders[e["id"]]["cancelled"] = True
        elif k == "ack":
            orders.pop(e["id"], None)
        elif k == "fill":
            o = orders[e["id"]]
            lots[o["c"]].extend([e["price"]] * e["qty"])
            costs += 625 * e["qty"]
            o["qty"] -= e["qty"]
            if not o["qty"]:
                del orders[e["id"]]
        elif k == "exit":
            c = e["c"]
            for _ in range(e["qty"]):
                entry = lots[c].pop(0)
                realized += (1 - 2*c) * (e["price"] - entry) * 1250
                costs += 625

    def reserve(c, price, fee):
        loss = max(0, (1 - 2*c) * (price - data["stops"][c]))
        return (loss + 1) * 1250 + fee

    opened = list(map(len, lots))
    basis = [[sum(row), len(row)] for row in lots]
    pending = [0, 0]
    risk = sum(reserve(c, p, 625) for c in range(2) for p in lots[c])
    for o in orders.values():
        if o.get("cancelled"):
            continue
        pending[o["c"]] += o["qty"]
        risk += o["qty"] * reserve(o["c"], o["price"], 1250)
    exposure = sum(opened) + sum(pending)
    t, n = data["target"], data["add"]
    unrealized = gross = net = projected = None
    if mark and now - mark["event_time_ns"] <= 10:
        price = mark["price"]
        unrealized = sum((1 - 2*c) * (price*q - total) * 1250
                         for c, (total, q) in enumerate(basis))
        gross = realized + unrealized
        net = gross - costs
        projected = risk + n * reserve(t, price, 1250)
    if halted:
        reason = "halt"
    elif uncertain:
        reason = "unknown"
    elif projected is None:
        reason = "stale"
    elif opened[t] + pending[t] + n > 3:
        reason = "campaign"
    elif exposure + n > data["cap"]:
        reason = "exposure"
    elif projected > data["budget"]:
        reason = "budget"
    else:
        reason = "allow"
    return dict(open=opened, pending=pending, exposure=exposure, basis=basis,
                realized=realized, costs=costs, unrealized=unrealized,
                gross=gross, net=net, risk=risk, projected=projected, reason=reason)
