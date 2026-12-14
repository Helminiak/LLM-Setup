def control(packet):
    zero = {"status": "invalid", "approved_qty": 0, "position": 0,
            "avg_entry_half_ticks": [0, 1], "realised_cents": 0,
            "unrealised_cents": 0, "fees_cents": 0,
            "equity_cents": 0, "drawdown_cents": 0, "blocked_by": "invalid"}

    def reject(code):
        out = dict(zero)
        out["status"] = code
        out["blocked_by"] = code
        return out

    if (packet["drawdown_limit_cents"] <= 0 or packet["starting_equity_cents"] < 0
            or packet["peak_equity_cents"] < packet["starting_equity_cents"]
            or packet["request_qty"] < 0 or packet["max_mark_age"] < 0):
        return reject("invalid")
    rates = {"outright": 1250, "calendar_spread": 250}
    if packet["leg"] not in rates:
        return reject("unknown_leg")
    rate = rates[packet["leg"]]

    rows = sorted(packet["events"], key=lambda row: row[1])
    pos = 0
    stack = []          # [contracts, half_tick_price], oldest first
    realised = fees = 0
    inhibited = False
    latest = None       # (time, ticks)
    for row in rows:
        tag, stamp = row[0], row[1]
        if tag == "mark":
            if stamp <= packet["now"] and packet["now"] - stamp <= packet["max_mark_age"]:
                if latest is None or stamp >= latest[0]:
                    latest = (stamp, row[2])
        elif tag == "fill":
            signed = row[3]
            half = row[4] * 2
            fees += row[5]
            if signed == 0:
                continue
            # Close as much of the opposite side as possible, oldest contracts first.
            closing = min(abs(signed), abs(pos)) if pos * signed < 0 else 0
            guard = closing
            while guard:
                bucket = stack[0]
                take = min(guard, bucket[0])
                if pos > 0:
                    realised += (half - bucket[1]) * take * rate // 2
                else:
                    realised += (bucket[1] - half) * take * rate // 2
                bucket[0] -= take
                guard -= take
                if bucket[0] == 0:
                    stack = stack[1:]
            if closing:
                pos -= (1 if pos > 0 else -1) * closing
            opening = abs(signed) - closing
            if opening:
                stack.append([opening, half])
                pos += opening if signed > 0 else -opening
        elif tag == "halt":
            inhibited = True
        elif tag == "release":
            if row[2] == "risk_owner":
                inhibited = False
        elif tag == "reconcile":
            pos = row[2]
            stack = [] if pos == 0 else [[abs(pos), row[3]]]
            realised, fees = row[4], row[5]
        elif tag == "cancel":
            continue

    count = abs(pos)
    if count:
        total = 0
        for qty, price in stack:
            total += qty * price
        a, b = total, count
        while b:
            a, b = b, a % b
        fraction = [total // a, count // a]
    else:
        total = 0
        fraction = [0, 1]

    if count and latest is None:
        status, allowed = ("halted", 0) if inhibited else ("no_mark", 0)
        cause = "halt" if inhibited else "no_mark"
        pnl = 0
        cash = packet["starting_equity_cents"] + realised - fees
        draw = max(packet["peak_equity_cents"], cash) - cash
    else:
        if count:
            sign = 1 if pos > 0 else -1
            pnl = sign * (latest[1] * 2 * count - total) * rate // 2
        else:
            pnl = 0
        cash = packet["starting_equity_cents"] + realised + pnl - fees
        draw = max(packet["peak_equity_cents"], cash) - cash
        if packet["signal_score"] > 0:
            want = packet["request_qty"]
        elif packet["signal_score"] < 0:
            want = -packet["request_qty"]
        else:
            want = 0
        if inhibited:
            status, allowed, cause = "halted", 0, "halt"
        elif draw >= packet["drawdown_limit_cents"]:
            status, cause = "drawdown_breach", "drawdown"
            if want * pos < 0:
                if abs(want) <= abs(pos):
                    allowed = want
                else:
                    allowed = -pos
            else:
                allowed = 0
        else:
            status, allowed, cause = "approved", want, "none"

    return {"status": status, "approved_qty": allowed, "position": pos,
            "avg_entry_half_ticks": fraction, "realised_cents": realised,
            "unrealised_cents": pnl, "fees_cents": fees,
            "equity_cents": cash, "drawdown_cents": draw, "blocked_by": cause}
