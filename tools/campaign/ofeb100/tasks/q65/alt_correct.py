from fractions import Fraction


def audit(data):
    cutoff = data["decision_time_ns"]
    rows = [r for r in data["events"] if r["recv_time_ns"] <= cutoff]
    fresh = any(r["kind"] == "quote" and r["event_time_ns"] >= cutoff - 100
                for r in rows)
    incident = cleared = approvals = attempts = 0
    trusted = True
    inventory = pending = cash = volume = 0
    average = Fraction(0)
    fills = set()
    for row in sorted(rows, key=lambda r: r["recv_time_ns"]):
        match row["kind"]:
            case "fill":
                key = row["id"]
                if key in fills:
                    continue
                fills.add(key)
                delta, price = row["qty"], row["price"]
                after = inventory + delta
                if abs(after) > abs(inventory):
                    average = (inventory * average + delta * price) / after
                cash -= delta * price
                inventory = after
                volume += abs(delta)
                pending -= abs(delta)
            case "order":
                pending = row["qty"]
            case "ack":
                pending = 0
            case "down":
                trusted = False
            case "sync":
                trusted = (inventory, pending) == (row["position"], row["working"])
            case "kill":
                incident += 1
            case "release":
                attempts += 1
                if cleared == incident or inventory or pending or not trusted:
                    continue
                if (row["role"], row["epoch"]) == (2, incident):
                    cleared = incident
                    approvals += 1

    active = incident != cleared
    blocked = next((i for i, ok in enumerate((not active, trusted, fresh), 1) if not ok), 0)
    total = 1250 * (cash + inventory * data["mark"])
    closed = int(1250 * (cash + inventory * average))
    fees = volume * 625
    return dict(epoch=incident, killed=int(active), accepted=approvals,
                denied=attempts-approvals, ready=int(trusted), fresh=int(fresh),
                position=inventory, working=pending, basis=int(abs(inventory)*average),
                reason=blocked, enter=int(not blocked), realized=closed,
                unrealized=total-closed, gross=total, costs=fees, net=total-fees,
                risk=1250*abs(inventory))
