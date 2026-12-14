def withdrawal(data):
    def abstain(code):
        return {"state": "ABSTAIN", "reason": code, "side": "NONE",
                "bid": [], "ask": [], "move": 0}

    half = 125 if data["instrument"] == "ES_SPREAD" else 625
    t_dec = data["decision_time_ns"]
    lo = t_dec - data["max_age_ns"]
    hi = t_dec + data["horizon_ns"]

    book = sorted([tuple(row) for row in data["snapshots"] if lo <= row[0] <= t_dec])
    tape = sorted([tuple(row) for row in data["prints"] if t_dec < row[0] <= hi])
    if not book:
        return abstain("STALE")
    for seq in (book, tape):
        for a, b in zip(seq, seq[1:]):
            if a[0] == b[0]:
                return abstain("DUP")
    if len(book) < 5:
        return abstain("THIN")

    now, before = book[-1], book[:-1]
    counts = len(before)
    bid_stats = [now[3], sum(row[3] for row in before), counts]
    ask_stats = [now[4], sum(row[4] for row in before), counts]

    live = []
    any_dropped = False
    for label, stats, px_index in (("BID", bid_stats, 1), ("ASK", ask_stats, 2)):
        if 4 * stats[0] * counts >= stats[1]:
            continue
        any_dropped = True
        if now[px_index] == before[-1][px_index]:
            live.append(label)

    move = (2 * tape[-1][1] - now[1] - now[2]) * half if tape else 0
    out = {"bid": bid_stats, "ask": ask_stats, "move": move}

    if len(live) == 2:
        return abstain("AMBIGUOUS")
    if not live:
        return dict(out, state="NONE", reason="ROLL" if any_dropped else "NO_DROP", side="NONE")
    side = live[0]
    if not tape or abs(move) < 10000:
        return dict(out, state="NONE", reason="NO_MOVE", side="NONE")
    away = (side == "BID" and move < 0) or (side == "ASK" and move > 0)
    if away:
        return dict(out, state="ALERT", reason="MOVE", side=side)
    return dict(out, state="NONE", reason="WRONG_WAY", side="NONE")
