# violates: position_reconciliation
def audit(data):
    now = data["decision_time_ns"]
    epoch = killed = accepted = denied = 0
    position = working = basis = realized = costs = 0
    ready = 1
    latest = None
    seen = set()
    for e in sorted(data["events"], key=lambda row: row["recv_time_ns"]):
        if e["recv_time_ns"] > now:
            break
        kind = e["kind"]
        if kind == "kill":
            epoch += 1
            killed = 1
        elif kind == "release":
            if (killed and e["role"] == 2 and e["epoch"] == epoch
                    and ready and position == working == 0):
                killed = 0
                accepted += 1
            else:
                denied += 1
        elif kind == "down":
            ready = 0
        elif kind == "sync":
            ready = int(abs(position) == abs(e["position"]) and working == e["working"])
        elif kind == "quote":
            stamp = e["event_time_ns"]
            if latest is None or stamp > latest:
                latest = stamp
        elif kind == "order":
            working = e["qty"]
        elif kind == "ack":
            working = 0
        elif kind == "fill" and e["id"] not in seen:
            seen.add(e["id"])
            q = e["qty"]
            size = abs(q)
            working -= size
            costs += 625 * size
            value = size * e["price"]
            if position * q < 0:
                released = basis * size // abs(position)
                realized += (1 if position > 0 else -1) * (value - released) * 1250
                basis -= released
            else:
                basis += value
            position += q

    fresh = int(latest is not None and now - latest <= 100)
    reason = 1 if killed else 2 if not ready else 3 if not fresh else 0
    unrealized = (abs(position) * data["mark"] - basis) * (1 if position > 0 else -1) * 1250
    gross = realized + unrealized
    return dict(epoch=epoch, killed=killed, accepted=accepted, denied=denied,
                ready=ready, fresh=fresh, position=position, working=working,
                basis=basis, reason=reason, enter=int(reason == 0),
                realized=realized, unrealized=unrealized, gross=gross,
                costs=costs, net=gross-costs, risk=abs(position)*1250)
