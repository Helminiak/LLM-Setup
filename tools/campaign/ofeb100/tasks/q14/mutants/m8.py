# violates: failsafe_on_stale_or_unknown
# unknown over stale precedence swapped
def assess(data):
    side = data["side"]
    now = data["decision_time_ns"]
    working = data["size"]
    units = []
    realized = costs = stage = invalid_id = 0
    halted = offline = broken = accepted = False
    fault = start = last = None
    seq = 0
    seen = set()
    for e in sorted(data["events"], key=lambda r: (r["recv_time_ns"], r["id"])):
        if e["recv_time_ns"] > now or e["id"] in seen:
            continue
        seen.add(e["id"])
        k = e["kind"]
        if k == "market":
            t = e["event_time_ns"]
            if broken or e["seq"] != seq + 1 or (last and t < last["event_time_ns"]):
                broken = True
                continue
            seq += 1
            last = e
            if fault:
                continue
            x = side * (e["price"] - data["level"])
            flow = side * e["delta"]
            if start is None:
                if x >= 2:
                    start = t
            elif not accepted:
                if x <= -1:
                    fault = "failed"
                elif t - start >= 60000000000:
                    accepted = e["trend"] == 1 and e["pct"] >= 70 and flow > 0
                    if not accepted:
                        fault = "weak"
            if not fault:
                cue = e["cue"]
                direction = side * e["direction"]
                if cue == "exhaust" and direction == 1:
                    stage = 1
                elif stage == 1 and cue == "absorb" and direction == 1 and abs(x) <= 4:
                    stage = 2
                elif stage == 2 and cue == "reload" and direction == -1 and abs(x) <= 4:
                    stage = 3
                elif (stage == 3 and cue == "flip" and direction == -1
                      and x <= -2 and flow <= -20 and e["pct"] >= 60):
                    stage = 4
                    fault = "flip"
            if fault:
                invalid_id = e["id"]
        elif k in ("halt", "release"):
            halted = k == "halt"
        elif k == "disconnect":
            offline = True
        elif k == "sync":
            offline = False
            working = e["working"]
        elif k == "ack":
            working = 0
        elif k in ("fill", "close"):
            n = e["qty"]
            costs += n * 625
            if k == "fill":
                working -= n
                units.extend([e["price"]] * n)
            else:
                realized += (n * e["price"] - sum(units[:n])) * side * 1250
                del units[:n]

    unrealized = (len(units) * last["price"] - sum(units)) * side * 1250 if last else 0
    if halted:
        decision = "halt"
    elif (offline or broken or not last) and last and now - last["event_time_ns"] > 5000000000:
        decision = "stale"
    elif offline or broken or not last:
        decision = "unknown"
    elif now - last["event_time_ns"] > 5000000000:
        decision = "stale"
    elif fault:
        decision = fault
    elif working == 0:
        decision = "done"
    elif not accepted or stage:
        decision = "wait"
    else:
        decision = "permit"
    return dict(decision=decision, stage=stage, invalid_id=invalid_id,
                position=side * len(units), working=working, realized=realized,
                unrealized=unrealized, costs=costs, net=realized + unrealized - costs)
