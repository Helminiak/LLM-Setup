# violates: rule8
import math


def control(packet):
    def blank(code):
        return {
            "status": code,
            "approved_qty": 0,
            "position": 0,
            "avg_entry_half_ticks": [0, 1],
            "realised_cents": 0,
            "unrealised_cents": 0,
            "fees_cents": 0,
            "equity_cents": 0,
            "drawdown_cents": 0,
            "blocked_by": code,
        }

    leg = packet["leg"]
    limit = packet["drawdown_limit_cents"]
    peak = packet["peak_equity_cents"]
    starting = packet["starting_equity_cents"]
    if limit <= 0 or peak < starting or starting < 0 or packet["request_qty"] < 0 or packet["max_mark_age"] < 0:
        return blank("invalid")
    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        return blank("unknown_leg")

    now = packet["now"]
    max_age = packet["max_mark_age"]
    pos = 0
    lots = []
    realised = 0
    fees = 0
    halted = False
    mark = None
    mark_t = None

    events = sorted(packet["events"], key=lambda e: e[1])
    for ev in events:
        kind = ev[0]
        t = ev[1]
        if kind == "fill":
            qty = ev[3]
            px_half = 2 * ev[4]
            fees += ev[5]
            if qty != 0:
                side = 1 if qty > 0 else -1
                q = abs(qty)
                opposite = pos != 0 and (pos > 0) != (qty > 0)
                reduce_q = min(q, abs(pos)) if opposite else 0
                if reduce_q:
                    need = reduce_q
                    while need:
                        lot = lots[0]
                        m = min(need, lot[0])
                        if pos > 0:
                            realised += (px_half - lot[1]) * m * tick_cents // 2
                        else:
                            realised += (lot[1] - px_half) * m * tick_cents // 2
                        lot[0] -= m
                        need -= m
                        if lot[0] == 0:
                            lots.pop(0)
                    pos += side * reduce_q
                leftover = q - reduce_q
                if leftover:
                    lots.append([leftover, px_half])
                    pos += side * leftover
        elif kind == "cancel":
            pass
        elif kind == "halt":
            halted = True
        elif kind == "release":
            if ev[2] == "risk_owner":
                halted = False
        elif kind == "reconcile":
            pos = ev[2]
            lots = [[abs(pos), ev[3]]] if pos != 0 else []
            realised = ev[4]
            fees = ev[5]
        elif kind == "mark":
            age = now - t
            if t <= now and age <= max_age:
                if mark is None or t > mark_t:
                    mark = ev[2]
                    mark_t = t

    open_qty = abs(pos)
    if open_qty:
        basis = sum(q * p for q, p in lots)
        g = math.gcd(basis, open_qty)
        avg = [basis // g, open_qty // g]
    else:
        basis = 0
        avg = [0, 1]

    if open_qty and mark is None:
        approved = 0
        unreal = 0
        equity = starting + realised - fees
        high = max(peak, equity)
        drawdown = high - equity
        if halted:
            status = "halted"
            blocked = "halt"
        else:
            status = "no_mark"
            blocked = "no_mark"
    else:
        if open_qty:
            diff = 2 * mark * open_qty - basis
            if pos < 0:
                diff = -diff
            unreal = diff * tick_cents // 2
        else:
            unreal = 0
        equity = starting + realised + unreal - fees
        high = max(peak, equity)
        drawdown = high - equity
        proposed = 0
        if packet["signal_score"] > 0:
            proposed = packet["request_qty"]
        elif packet["signal_score"] < 0:
            proposed = -packet["request_qty"]
        if open_qty and drawdown >= limit:
            status = "drawdown_breach"
            blocked = "drawdown"
            if proposed == 0 or pos == 0 or (proposed > 0) == (pos > 0):
                approved = 0
            elif abs(proposed) <= abs(pos):
                approved = proposed
            else:
                approved = -pos
        elif halted:
            status = "halted"
            approved = 0
            blocked = "halt"
        elif drawdown >= limit:
            status = "drawdown_breach"
            blocked = "drawdown"
            if proposed == 0 or pos == 0 or (proposed > 0) == (pos > 0):
                approved = 0
            elif abs(proposed) <= abs(pos):
                approved = proposed
            else:
                approved = -pos
        else:
            status = "approved"
            blocked = "none"
            approved = proposed

    return {
        "status": status,
        "approved_qty": approved,
        "position": pos,
        "avg_entry_half_ticks": avg,
        "realised_cents": realised,
        "unrealised_cents": unreal,
        "fees_cents": fees,
        "equity_cents": equity,
        "drawdown_cents": drawdown,
        "blocked_by": blocked,
    }
