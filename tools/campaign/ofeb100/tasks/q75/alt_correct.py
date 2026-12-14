"""Alternative correct implementation: tick-index arithmetic and an explicit phase machine.

Deliberately unlike `reference.py`: prices are converted to tick indices once, fills are collected
as (contracts, tick index) pairs and only converted back to cents at the end, and the scan is
driven by a phase name rather than a boolean.
"""
PHASES = ("waiting", "working")


def _verdict(action, reason, seq=None, price=None, gap=None, contracts=0, money=0,
             average=None, drift=None):
    return {"action": action, "reason": reason, "trigger_seq": seq,
            "trigger_price_cents": price, "trigger_gap_ticks": gap,
            "filled_qty": contracts, "notional_cents": money,
            "avg_price_cents": average, "slippage_cents": drift}


def evaluate_order(payload):
    step = payload["instrument_tick_cents"]
    spec = payload["order"]
    buying = spec["side"] == "buy"
    want = spec["qty"]
    trigger_at = spec["trigger_cents"] // step
    limit_at = None if spec["limit_cents"] is None else spec["limit_cents"] // step
    limited = spec["order_type"] == "stop_limit"

    if limited and ((limit_at < trigger_at) if buying else (limit_at > trigger_at)):
        return _verdict("reject", "invalid_limit")

    prints = payload["tape"]
    if not prints:
        return _verdict("abstain", "empty_tape")

    phase = PHASES[0]
    seq = price = gap = None
    taken = []          # (contracts, tick index)
    held = 0
    for tick_row in prints:
        cents = tick_row["price_cents"]
        tick = cents // step
        if cents != tick * step:
            return _verdict("abstain", "off_tick_print")
        if phase == PHASES[0]:
            reached = tick >= trigger_at if buying else tick <= trigger_at
            if not reached:
                continue
            phase = PHASES[1]
            seq, price = tick_row["seq"], cents
            gap = tick - trigger_at if buying else trigger_at - tick
        inside = True
        if limited:
            inside = tick <= limit_at if buying else tick >= limit_at
        if not inside:
            continue
        room = want - held
        chunk = tick_row["size"] if tick_row["size"] < room else room
        taken.append((chunk, tick))
        held += chunk
        if held == want:
            break

    if phase == PHASES[0]:
        return _verdict("untriggered", "not_triggered")
    if not taken:
        return _verdict("unfilled", "limit_blocked", seq, price, gap)
    tick_total = sum(chunk * tick for chunk, tick in taken)
    money = tick_total * step
    if buying:
        drift = money - want_ref(held, spec["trigger_cents"])
    else:
        drift = want_ref(held, spec["trigger_cents"]) - money
    done = held == want
    return _verdict("fill" if done else "partial", "filled" if done else "partial_fill",
                    seq, price, gap, held, money, money // held, drift)


def want_ref(held, trigger_cents):
    """Cents at the trigger price for the quantity that actually filled."""
    return held * trigger_cents
