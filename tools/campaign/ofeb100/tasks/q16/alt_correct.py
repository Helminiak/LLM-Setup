def campaign(data):
    now = data["decision_time_ns"]
    stream = sorted((x for x in data["events"] if x["recv_time_ns"] <= now),
                    key=lambda x: x["recv_time_ns"])
    newest = {}
    start = 0
    for i, x in enumerate(stream):
        newest[x["kind"]] = (i, x)
        if x["kind"] == "sync":
            start = i + 1
    snapshot = newest.get("sync", (-1, {}))[1]
    inventory = [list(reversed(a)) for a in snapshot.get("lots", [[], []])]
    working = {x["id"]: (x["c"], x["price"], x["qty"])
               for x in snapshot.get("orders", [])}
    profit = snapshot.get("realized", 0)
    fees = snapshot.get("costs", 0)
    cursor = snapshot.get("through", 0)
    trusted = True
    for x in stream[start:]:
        action = x["kind"]
        if action == "down":
            trusted = False
        if x.get("seq", 0) <= cursor:
            continue
        trusted = trusted and x["seq"] == cursor + 1
        cursor = x["seq"]
        key = x.get("id")
        if action == "order":
            working[key] = (x["c"], x["price"], x["qty"])
        if action == "ack":
            working.pop(key, None)
        if action in ("fill", "exit"):
            count = x["qty"]
            fees += count * 625
            if action == "fill":
                side, limit, left = working.pop(key)
                if left > count:
                    working[key] = (side, limit, left-count)
                inventory[side][:0] = [x["price"]] * count
            else:
                side = x["c"]
                removed = inventory[side][-count:]
                del inventory[side][-count:]
                profit += (1250, -1250)[side] * (count*x["price"] - sum(removed))

    quote = newest.get("mark", (-1, None))[1]
    fresh = quote is not None and quote["event_time_ns"] >= now-10
    size = data["add"]
    side = data["target"]
    resting = [[], []]
    for c, p, q in working.values():
        resting[c].extend([p]*q)
    live = [len(a) for a in inventory]
    waiting = [len(a) for a in resting]
    total = sum(live + waiting)

    def stress():
        cents = 0
        for c, stop in enumerate(data["stops"]):
            cents += 1875 * live[c] + 2500 * len(resting[c])
            for price in inventory[c] + resting[c]:
                if (price > stop and c == 0) or (price < stop and c == 1):
                    cents += abs(stop-price)*1250
        return cents

    answer = dict(open=live, pending=waiting, exposure=total,
                  basis=[[sum(a), len(a)] for a in inventory],
                  realized=profit, costs=fees, risk=stress(),
                  projected=None, gross=None, unrealized=None, net=None)
    decision = "stale"
    if fresh:
        px = quote["price"]
        pnl = 1250 * (sum(px-p for p in inventory[0]) + sum(p-px for p in inventory[1]))
        resting[side].extend([px]*size)
        answer.update(unrealized=pnl, gross=profit+pnl, net=profit+pnl-fees,
                      projected=stress())
        decision = "allow" if answer["projected"] <= data["budget"] else "budget"
        if size + total > data["cap"]:
            decision = "exposure"
        if size + live[side] + waiting[side] >= 4:
            decision = "campaign"
    if not trusted:
        decision = "unknown"
    if newest.get("halt", (-1,))[0] > newest.get("release", (-1,))[0]:
        decision = "halt"
    answer["reason"] = decision
    return answer
