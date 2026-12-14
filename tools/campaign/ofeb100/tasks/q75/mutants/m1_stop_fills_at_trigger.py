# violates: deterministic_limits
# The gap is ignored: a triggered stop is valued at its trigger price instead of the price
# the tape printed, so every fill-price rule in the spec is broken while quantities are not.
"""Replay one working order against the printed tape and classify its outcome.

Every price is an integer number of cents. The tape is consumed in the order given, which is
increasing `seq` with non-decreasing `ts_ns`. Nothing here divides except the stated integer
averages, and every price difference is an exact multiple of `instrument_tick_cents`.
"""

_REJECT = {"action": "reject", "reason": "invalid_limit", "trigger_seq": None,
           "trigger_price_cents": None, "trigger_gap_ticks": None, "filled_qty": 0,
           "notional_cents": 0, "avg_price_cents": None, "slippage_cents": None}


def _closed(action, reason):
    return {"action": action, "reason": reason, "trigger_seq": None,
            "trigger_price_cents": None, "trigger_gap_ticks": None, "filled_qty": 0,
            "notional_cents": 0, "avg_price_cents": None, "slippage_cents": None}


def evaluate_order(payload):
    tick = payload["instrument_tick_cents"]
    order = payload["order"]
    order_type = order["order_type"]
    buy = order["side"] == "buy"
    qty = order["qty"]
    trigger = order["trigger_cents"]
    limit = order["limit_cents"]
    tape = payload["tape"]

    # Rule 1: an order whose limit is on the wrong side of its trigger is rejected, whatever
    # the tape says.
    if order_type == "stop_limit":
        if (limit < trigger) if buy else (limit > trigger):
            return dict(_REJECT)

    # Rule 2: an empty tape cannot establish a trigger or an absence of one.
    if len(tape) == 0:
        return _closed("abstain", "empty_tape")

    triggered = False
    trigger_seq = None
    trigger_price = None
    gap_ticks = None
    filled = 0
    notional = 0

    for print_row in tape:
        price = print_row["price_cents"]

        # Rule 3a: a print off the instrument's tick grid makes both the trigger state and any
        # fill price unreconcilable, so no answer is given.
        if price % tick != 0:
            return _closed("abstain", "off_tick_print")

        # Rule 3b: first print to satisfy the trigger condition activates the order. Inclusive.
        if not triggered:
            if (price >= trigger) if buy else (price <= trigger):
                triggered = True
                trigger_seq = print_row["seq"]
                trigger_price = price
                gap_ticks = ((price - trigger) // tick) if buy else ((trigger - price) // tick)

        if not triggered:
            continue

        # Rule 3c: a working order takes at most what the print offers and never more than the
        # quantity left; a stop-limit takes only prints inside its limit.
        if order_type == "stop_limit":
            if not ((price <= limit) if buy else (price >= limit)):
                continue
        take = print_row["size"]
        if take > qty - filled:
            take = qty - filled
        filled += take
        notional += take * trigger

        # Rule 3d: nothing after the completion of the order is read.
        if filled == qty:
            break

    # Rule 4: classify.
    if not triggered:
        return _closed("untriggered", "not_triggered")
    if filled == 0:
        return {"action": "unfilled", "reason": "limit_blocked", "trigger_seq": trigger_seq,
                "trigger_price_cents": trigger_price, "trigger_gap_ticks": gap_ticks,
                "filled_qty": 0, "notional_cents": 0, "avg_price_cents": None,
                "slippage_cents": None}

    complete = filled == qty
    spread = notional - filled * trigger if buy else filled * trigger - notional
    return {"action": "fill" if complete else "partial",
            "reason": "filled" if complete else "partial_fill",
            "trigger_seq": trigger_seq, "trigger_price_cents": trigger_price,
            "trigger_gap_ticks": gap_ticks, "filled_qty": filled,
            "notional_cents": notional, "avg_price_cents": notional // filled,
            "slippage_cents": spread}
