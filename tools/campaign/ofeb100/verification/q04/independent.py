from collections.abc import Mapping


def assess(events, target_side, target_price_tick, decision_time_ns,
           min_aggressive_qty, min_replenishment_qty):
    if target_side not in ("A", "B"):
        raise ValueError("target_side must be A or B")
    if any(type(value) is not int for value in (
        target_price_tick, decision_time_ns, min_aggressive_qty, min_replenishment_qty
    )):
        raise ValueError("price, horizon, and thresholds must be integers")
    if min_aggressive_qty < 0 or min_replenishment_qty < 0:
        raise ValueError("thresholds must be non-negative")
    if isinstance(events, (str, bytes, bytearray, Mapping)):
        raise ValueError("events must be an iterable of event mappings")
    try:
        event_iterator = iter(events)
    except TypeError as error:
        raise ValueError("events must be an iterable of event mappings") from error

    eligible = []
    for event in event_iterator:
        if not isinstance(event, Mapping):
            raise ValueError("an event must be a mapping")
        kind = event.get("kind")
        if kind not in ("book", "trade") or event.get("side") not in ("A", "B"):
            raise ValueError("invalid event kind or side")
        quantity_fields = ("displayed_qty",) if kind == "book" else (
            "qty", "displayed_before", "displayed_after"
        )
        integer_fields = ("price_tick", "event_time_ns", "recv_time_ns", "decision_time_ns")
        if any(type(event.get(field)) is not int for field in integer_fields + quantity_fields):
            raise ValueError("event prices, timestamps, and quantities must be integers")
        if any(event[field] < 0 for field in quantity_fields):
            raise ValueError("event quantities must be non-negative")
        if kind == "trade" and event.get("aggressor") not in ("buy", "sell", "unknown"):
            raise ValueError("invalid trade aggressor")
        if event["recv_time_ns"] <= decision_time_ns and event["decision_time_ns"] <= decision_time_ns:
            eligible.append(event)

    eligible.sort(key=lambda event: (event["event_time_ns"], event["recv_time_ns"]))
    aggressor = "buy" if target_side == "A" else "sell"
    beyond_tick = target_price_tick + (1 if target_side == "A" else -1)
    aggressive_qty = replenished_qty = continuation_qty = unknown_qty = final_displayed_qty = 0
    has_unknown_trade = False
    for event in eligible:
        if event["side"] != target_side:
            continue
        if event["price_tick"] != target_price_tick:
            if (event["kind"] == "trade" and event["price_tick"] == beyond_tick
                    and event["aggressor"] == aggressor):
                continuation_qty += event["qty"]
            continue
        if event["kind"] == "book":
            final_displayed_qty = event["displayed_qty"]
            continue

        quantity = event["qty"]
        if event["aggressor"] == aggressor:
            aggressive_qty += quantity
        if event["aggressor"] == "unknown":
            has_unknown_trade = True
            unknown_qty += quantity
        final_displayed_qty = event["displayed_after"]
        residual = max(0, event["displayed_before"] - quantity)
        replenished_qty += max(0, final_displayed_qty - residual)

    enough_volume = aggressive_qty >= min_aggressive_qty
    enough_replenishment = replenished_qty >= min_replenishment_qty
    absorption_evidence = enough_volume and enough_replenishment and final_displayed_qty > 0
    label = "abstain"
    if has_unknown_trade:
        reason = "unknown_aggressor_direction"
    elif absorption_evidence and continuation_qty > 0:
        reason = "conflicting_absorption_and_exhaustion_evidence"
    elif absorption_evidence and continuation_qty == 0:
        label, reason = "absorption", "replenishment_after_aggressive_trades"
    elif enough_volume and final_displayed_qty == 0 and continuation_qty > 0 and not enough_replenishment:
        label, reason = "exhaustion", "level_consumed_with_continuation"
    elif not enough_volume:
        reason = "insufficient_aggressive_volume"
    else:
        reason = "insufficient_evidence"

    return {
        "label": label,
        "reason": reason,
        "aggressive_qty": aggressive_qty,
        "replenished_qty": replenished_qty,
        "continuation_qty": continuation_qty,
        "unknown_qty": unknown_qty,
        "final_displayed_qty": final_displayed_qty,
    }
