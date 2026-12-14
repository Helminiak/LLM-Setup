def classify(packet):
    EMPTY = {"status": "invalid", "state": "UNKNOWN", "unknown_cause": "",
             "halt_count": 0, "reopen_cents": 0, "reopen_volume": 0,
             "max_move_cents": 0}

    def shell(status):
        out = dict(EMPTY)
        out["status"] = status
        return out

    reference = packet["reference_ticks"]
    band = packet["band_cents"]
    if reference <= 0 or band <= 0:
        return shell("invalid")
    ticks_per_point = 5000
    tick = {"outright": ticks_per_point // 4,
            "calendar_spread": ticks_per_point // 20}.get(packet["instrument"])
    if tick is None:
        return shell("unknown_instrument")

    # A band expressed in whole ticks removes the multiplication from the test.
    slack = band // tick
    minutes = sorted(packet["events"])

    state, cause = "UNKNOWN", ""
    held, broken, cursor = False, False, None
    halts = furthest = price_cents = lots = 0

    for event in minutes:
        when, seq, what = event[0], event[1], event[2]
        if what == "sync":
            cursor = seq + 1
            broken = False
            report = event[3]
            if report == "HALTED":
                state, cause, held = "HALTED", "", True
            elif report == "TRADING":
                state, cause, held = "TRADING", "", False
            else:
                state, cause, held = "UNKNOWN", "sync", False
            continue
        if cursor is not None and cursor != seq:
            broken, state, cause = True, "UNKNOWN", "gap"
        cursor = seq + 1

        if what == "obs":
            span = abs(event[3] - reference)
            furthest = max(furthest, span)
        elif what == "halt":
            halts += 1
            held, state, cause = True, "HALTED", ""
        elif what == "unknown":
            state, cause = "UNKNOWN", "notice"
        elif what == "open":
            if not broken and not held:
                state, cause = "TRADING", ""
        elif what == "reopen" and not broken:
            quote, volume = event[3], event[4]
            if quote > 0 and volume > 0 and abs(quote - reference) <= slack:
                state, cause, held = "TRADING", "", False
                price_cents, lots = quote * tick, volume
            else:
                state, cause = "UNKNOWN", "auction"

    return {
        "status": state.lower(),
        "state": state,
        "unknown_cause": cause,
        "halt_count": halts,
        "reopen_cents": price_cents,
        "reopen_volume": lots,
        "max_move_cents": furthest * tick,
    }
