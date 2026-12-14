def reconcile(packet):
    def blank(code):
        return {"status": code, "used": [], "reassigned": [], "unmapped": [], "cents": 0}

    windows = sorted(packet["sessions"], key=lambda w: w[1])
    bound = packet["skew_limit"]
    if bound < 0 or not windows:
        return blank("invalid")
    names = [w[0] for w in windows]
    if len(set(names)) != len(names):
        return blank("invalid")
    for sid, begin, finish in windows:
        if begin >= finish:
            return blank("invalid")
    for left, right in zip(windows, windows[1:]):
        if right[1] < left[2]:
            return blank("invalid")

    rates = {"outright": 1250, "calendar_spread": 250}
    if packet["leg"] not in rates:
        return blank("unknown_leg")
    delta = packet["offset"]
    if not -bound <= delta <= bound:
        return blank("skew_exceeded")

    tick = rates[packet["leg"]]
    kept = []
    moved = []
    lost = []
    total = 0
    opening = windows[0][1]
    closing = windows[-1][2]
    for report in packet["reports"]:
        ident, source, stamp, label, size, price = report
        moment = stamp - delta if source == "feed" else stamp
        seat = None
        for row in windows:
            if row[1] <= moment < row[2]:
                seat = row[0]
                break
        if seat is None:
            if moment < opening:
                why = "before_open"
            elif moment >= closing:
                why = "after_close"
            else:
                why = "gap"
            lost.append((ident, why))
            continue
        total += size * price * tick
        if seat == label:
            kept.append(ident)
        else:
            moved.append((ident, label, seat))

    kept.sort()
    moved.sort()
    lost.sort()
    return {
        "status": "partial" if lost else "ok",
        "used": kept,
        "reassigned": [[a, b, c] for a, b, c in moved],
        "unmapped": [[a, b] for a, b in lost],
        "cents": total,
    }
