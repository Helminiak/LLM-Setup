# violates: research_audit
def estimate(data):
    cutoff = data["decision_time_ns"]
    horizon = data["horizon_ns"]
    age = data["max_age_ns"]
    seen = set()
    groups = {}
    for f in data["fills"]:
        if not f["own"] or f["recv_time_ns"] > cutoff:
            continue
        sid = f["session"]
        key = sid, f["execution"]
        if key in seen:
            continue
        seen.add(key)
        t = f["event_time_ns"]
        g = groups.setdefault((sid, f["parent"]), [t, t+horizon, 0, set()])
        g[0] = min(g[0], t)
        g[1] = max(g[1], t+horizon)
        g[2] += f["qty"]
        g[3].add(f["side"])

    def mark(sid, at, pre):
        best = None
        for q in data["quotes"]:
            t = q["event_time_ns"]
            if q["session"] != sid or q["recv_time_ns"] > at or at-t > age:
                continue
            if (t < at if pre else at-horizon < t <= at):
                if best is None or t > best[0]:
                    best = t, q["bid"] + q["ask"]
        return None if best is None else best[1]

    controls = {(s, d): b for s, d, b in data["controls"]}
    rows = []
    total = size = 0
    for key, (start, end, qty, sides) in sorted(groups.items()):
        sid, parent = key
        x = 0
        if 0 in sides or len(sides) != 1:
            reason = "SIDE"
        elif end > cutoff:
            reason = "PENDING"
        elif any(k != key and k[0] == sid and a <= end and start <= b
                 for k, (a, b, _, _) in groups.items()):
            reason = "OVERLAP"
        elif (pre := mark(sid, start, True)) is None:
            reason = "PRE"
        elif (post := mark(sid, end, False)) is None:
            reason = "POST"
        elif (sid, next(iter(sides))) not in controls:
            reason = "CONTROL"
        else:
            reason = "USED"
            side = next(iter(sides))
            x = side * (post - pre) - controls[sid, side]
            total += qty*x
            size += qty
        rows.append([sid, parent, qty, reason, x])
    labels = ["CAUSAL", "FREEZE", "LOSO", "BLOCK", "BH", "FORWARD"]
    return dict(rows=rows, impact=[total, size] if size else [],
                uncertainty="DESCRIPTIVE_ONLY" if size else "NO_SAMPLE",
                missing=[k for k, ok in zip(labels, data["audit"]) if not ok and k != "BH"])
