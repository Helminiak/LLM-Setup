# violates: visible_prefix
def audit(events, decision):
    limit = max([decision["through"]] + [e["seq"] for e in events if e["session"] == decision["session"] and e["recv_time_ns"] <= decision["decision_time_ns"]])
    slots = {}
    for e in events:
        if e["session"] != decision["session"] or e["seq"] > limit:
            continue
        if e["recv_time_ns"] > decision["decision_time_ns"]:
            continue
        version = (e["event_time_ns"], e["trade"], e["ticks"], e["qty"])
        slots.setdefault(e["seq"], set()).add(version)

    live = {}
    for seq in range(1, limit + 1):
        copies = slots.get(seq, set())
        if len(copies) != 1:
            return dict(status="conflict" if copies else "missing", slot=seq,
                        active=[], profile=[], vpoc=[])
        _, trade, tick, qty = next(iter(copies))
        if qty:
            live[trade] = (seq, tick, qty)
        else:
            live.pop(trade, None)

    totals = {}
    for _, tick, qty in live.values():
        totals[tick] = totals.get(tick, 0) + qty
    profile = [[t, totals[t]] for t in sorted(totals)]
    active = [[k, live[k][0]] for k in sorted(live)]
    vpoc = []
    status = "empty"
    if profile:
        winner = max(profile, key=lambda p: p[1])[0]
        vpoc = [winner]
        status = "supported" if winner == decision["claim"] else "contradicted"
    return dict(status=status, slot=0, active=active, profile=profile, vpoc=vpoc)


def reconstruct(record):
    return {"audits": [audit(record["events"], d) for d in record["decisions"]]}
