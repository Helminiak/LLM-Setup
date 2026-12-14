# violates: causal_snapshot
# A sequence gap after an apparent exit is not detected because the exit returns early.
def replay(t):
    visible = {}
    for e in t["events"]:
        s = e["seq"]
        if s <= t["last_seq"] and e["recv_time_ns"] <= t["decision_time_ns"]:
            if s not in visible or visible[s]["rev"] < e["rev"]:
                visible[s] = e
    row = dict(status="unknown", filled=0, realized=0, unrealized=0,
               gross=0, costs=0, net=0, risk=0)
    side, price, stop = t["side"], t["limit"], t["stop"]
    ahead, qty, move = t["ahead"], 0, 0
    state = "open"
    expected = 1
    for s in sorted(visible):
        if s != expected:
            return row
        expected += 1
        e = visible[s]
        at = e["event_time_ns"]
        if at < t["live_ns"] or at > t["end_ns"]:
            continue
        if at < t["cancel_ns"]:
            if e["kind"] == "sweep" and e["aggressor"] == -side:
                for level, volume in e["prints"]:
                    if level != price:
                        continue
                    used = min(ahead, volume)
                    ahead -= used
                    qty += min(t["size"] - qty, volume - used)
        elif qty and e["kind"] == "range":
            moves = [side * (e[k] - price) for k in ("low", "high")]
            if min(moves) <= -stop:
                state, move = "stop", -stop
                break
            if max(moves) >= 8:
                state, move = "target", 8
                break
            move = side * (e["close"] - price)
            if at == t["end_ns"]:
                state = "time"
                break

    if state == "open" and len(visible) != t["last_seq"]:
        return row
    if not qty:
        row["status"] = "unfilled"
        return row
    gross = move * qty * 1250
    costs = qty * (625 if state == "open" else 1250)
    row.update(status=state, filled=qty, gross=gross, costs=costs, net=gross-costs)
    if state == "open":
        row["unrealized"] = gross
        row["risk"] = gross + qty * (stop * 1250 + 625)
    else:
        row["realized"] = gross
    return row


def simulate(batch):
    rows = [replay(t) for t in batch["trials"]]
    outcomes = [r["net"] for r in rows if r["status"] in ("stop", "target", "time")]
    total, n = sum(outcomes), len(outcomes)
    return dict(rows=rows, closed=n, net_closed=total,
                expectancy=[total, n] if n else [], uncertainty="unestimated")
