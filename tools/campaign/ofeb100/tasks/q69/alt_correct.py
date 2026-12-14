def audit(x):
    f = x["freeze_ns"]
    if f == -1 or f >= x["access_ns"]:
        return dict(status="UNFROZEN", rows=[])
    stream = sorted(x["events"], key=lambda a: a["recv_time_ns"], reverse=True)
    current = {}
    rows = []
    severity = 0
    for t, used in sorted((d["decision_time_ns"], d["used"]) for d in x["decisions"]):
        while stream and stream[-1]["recv_time_ns"] <= t:
            a = stream.pop()
            key = a["id"]
            record = (a["event_time_ns"], a["active"], a["volume"])
            current[key] = max(record, current.get(key, record))
        absent = sorted(i for i in x["ids"] if i not in current)
        if absent:
            severity = max(severity, 1)
            rows.append([t, "UNKNOWN", absent, [], [], []])
            continue
        seats, end = [], []
        for i in sorted(current, key=lambda i: (-current[i][2], i)):
            _, live, v = current[i]
            if not live or v < x["floor"]:
                continue
            if len(seats) < x["k"]:
                seats.append(i)
            if i in x["terminal"] and len(end) < x["k"]:
                end.append(i)
        loss = sorted(i for i in seats if i not in used)
        gain = sorted(i for i in used if i not in seats)
        reason = "MATCH"
        if loss or gain:
            severity = 2
            reason = "SURVIVOR" if sorted(end) == sorted(used) else "SELECTION"
        rows.append([t, reason, [], seats, loss, gain])
    return dict(rows=rows, status=["PASS", "ABSTAIN", "REJECT"][severity])
