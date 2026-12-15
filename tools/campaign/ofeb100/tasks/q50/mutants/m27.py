# violates: rule 5
def classify(packet):
    def early(status):
        return {
            "status": status,
            "state": "UNKNOWN",
            "unknown_cause": "",
            "halt_count": 0,
            "reopen_cents": 0,
            "reopen_volume": 0,
            "max_move_cents": 0,
        }

    band = packet["band_cents"]
    reference = packet["reference_ticks"]
    if band < 1 or reference < 1:
        return early("invalid")
    leg = packet["instrument"]
    if leg == "outright":
        tick = 1250
    elif leg == "calendar_spread":
        tick = 250
    else:
        return early("unknown_instrument")

    rows = sorted(packet["events"], key=lambda row: row[0])
    state = "UNKNOWN"
    cause = ""
    halted = False
    gap = False
    expected = None
    halt_count = 0
    reopen_cents = 0
    reopen_volume = 0
    max_move = 0

    for row in rows:
        seq = row[1]
        kind = row[2]
        if kind == "sync":
            status = row[3]
            gap = False
            expected = seq + 1
            if status == "TRADING":
                state, cause, halted = "TRADING", "", False
            elif status == "HALTED":
                state, cause, halted = "HALTED", "", True
            elif status == "UNKNOWN":
                state, cause, halted = "UNKNOWN", "sync", True
            else:
                state, cause, halted = "UNKNOWN", "sync", False
            continue

        if expected is not None and seq != expected:
            gap = True
            state, cause = "UNKNOWN", "gap"
        expected = seq + 1

        if kind == "obs":
            move = abs(row[3] - reference) * tick
            if move > max_move:
                max_move = move
        elif kind == "halt":
            halt_count += 1
            halted = True
            state, cause = "HALTED", ""
        elif kind == "unknown":
            state, cause = "UNKNOWN", "notice"
        elif kind == "open":
            if not gap and not halted:
                state, cause = "TRADING", ""
        elif kind == "reopen":
            if gap:
                continue
            price, volume = row[3], row[4]
            in_band = abs(price - reference) * tick <= band
            if price > 0 and volume > 0 and in_band:
                state, cause, halted = "TRADING", "", False
                reopen_cents = price * tick
                reopen_volume = volume
            else:
                state, cause = "UNKNOWN", "auction"

    status = {"TRADING": "trading", "HALTED": "halted", "UNKNOWN": "unknown"}[state]
    return {
        "status": status,
        "state": state,
        "unknown_cause": cause,
        "halt_count": halt_count,
        "reopen_cents": reopen_cents,
        "reopen_volume": reopen_volume,
        "max_move_cents": max_move,
    }
