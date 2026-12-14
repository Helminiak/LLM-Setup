# violates: move_economics_direction
def withdrawal(data):
    def abstain(reason):
        return {"state": "ABSTAIN", "reason": reason, "side": "NONE",
                "bid": [], "ask": [], "move": 0}

    tick = 1250 if data["instrument"] == "ES" else 250
    dt = data["decision_time_ns"]
    snaps = [s for s in data["snapshots"] if dt - data["max_age_ns"] <= s[0] <= dt]
    if not snaps:
        return abstain("STALE")
    snaps.sort(key=lambda s: s[0])
    prints = [p for p in data["prints"] if dt < p[0] <= dt + data["horizon_ns"]]
    prints.sort(key=lambda p: p[0])
    if any(snaps[i][0] == snaps[i - 1][0] for i in range(1, len(snaps))):
        return abstain("DUP")
    if any(prints[i][0] == prints[i - 1][0] for i in range(1, len(prints))):
        return abstain("DUP")
    if len(snaps) < 5:
        return abstain("THIN")

    cur, hist = snaps[-1], snaps[:-1]
    prev = hist[-1]
    n = len(hist)
    bid = [cur[3], sum(s[3] for s in hist), n]
    ask = [cur[4], sum(s[4] for s in hist), n]
    dropped = {"BID": 4 * bid[0] * n < bid[1], "ASK": 4 * ask[0] * n < ask[1]}
    roll = {"BID": cur[1] != prev[1], "ASK": cur[2] != prev[2]}
    live = [side for side in ("BID", "ASK") if dropped[side] and not roll[side]]

    move = 0
    if prints:
        move = (2 * prints[-1][1] - cur[1] - cur[2]) * (tick // 2)

    if not dropped["BID"] and not dropped["ASK"]:
        return {"state": "NONE", "reason": "NO_DROP", "side": "NONE",
                "bid": bid, "ask": ask, "move": move}
    if not live:
        return {"state": "NONE", "reason": "ROLL", "side": "NONE",
                "bid": bid, "ask": ask, "move": move}
    if len(live) == 2:
        return abstain("AMBIGUOUS")
    side = live[0]
    if not prints or abs(move) <= 10000:
        return {"state": "NONE", "reason": "NO_MOVE", "side": "NONE",
                "bid": bid, "ask": ask, "move": move}
    if (side == "BID" and move < 0) or (side == "ASK" and move > 0):
        return {"state": "ALERT", "reason": "MOVE", "side": side,
                "bid": bid, "ask": ask, "move": move}
    return {"state": "NONE", "reason": "WRONG_WAY", "side": "NONE",
            "bid": bid, "ask": ask, "move": move}
