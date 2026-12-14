# violates: failsafe_on_stale_or_unknown
def audit(data):
    cutoff = data["decision_time_ns"]
    incident = blocked = releases = denials = 0
    reconciled = 1
    held = pending = cost_basis = cash = fees = 0
    executions = set()
    heartbeat = 0
    for msg in sorted(data["events"], key=lambda item: item["recv_time_ns"]):
        if msg["recv_time_ns"] > cutoff:
            break
        action = msg["kind"]
        if action == "kill":
            blocked = 1
            incident += 1
        elif action == "release":
            authorized = msg["role"] == 2 and msg["epoch"] == incident
            if authorized and blocked and reconciled and held == pending == 0:
                releases += 1
                blocked = 0
            else:
                denials += 1
        elif action == "down":
            reconciled = 0
        elif action == "sync":
            reconciled = int(held == msg["position"] and pending == msg["working"])
        elif action == "quote":
            if cutoff - msg["recv_time_ns"] <= 100:
                heartbeat = 1
        elif action == "order":
            pending = msg["qty"]
        elif action == "ack":
            pending = 0
        elif action == "fill" and msg["id"] not in executions:
            executions.add(msg["id"])
            delta = msg["qty"]
            pending -= abs(delta)
            cash -= delta * msg["price"]
            fees += abs(delta) * 625
            if held * delta < 0:
                cost_basis = cost_basis * abs(held + delta) // abs(held)
            else:
                cost_basis += abs(delta) * msg["price"]
            held += delta

    gross = (cash + held * data["mark"]) * 1250
    signed_basis = -cost_basis if held < 0 else cost_basis
    booked = (cash + signed_basis) * 1250
    code = 1 if blocked else 2 if not reconciled else 3 if not heartbeat else 0
    return dict(epoch=incident, killed=blocked, accepted=releases, denied=denials,
                ready=reconciled, fresh=heartbeat, position=held, working=pending,
                basis=cost_basis, reason=code, enter=int(code == 0),
                realized=booked, unrealized=gross - booked, gross=gross,
                costs=fees, net=gross - fees, risk=1250 * abs(held))
