"""Classify the supplied synthetic evidence at the decision horizon."""


def assess(
    events, target_side, target_price_tick, decision_time_ns,
    min_aggressive_qty, min_replenishment_qty,
):
    """Return the classification, its reason, and the observed integer metrics."""
    direction, tick_step = {"A": ("buy", 1), "B": ("sell", -1)}[target_side]
    continuation_price = target_price_tick + tick_step
    eligible = sorted(
        (
            event for event in events
            if event["recv_time_ns"] <= decision_time_ns
            and event["decision_time_ns"] <= decision_time_ns
        ),
        key=lambda event: (event["event_time_ns"], event["recv_time_ns"]),
    )

    aggressive_qty = 0
    replenished_qty = 0
    continuation_qty = 0
    unknown_qty = 0
    final_displayed_qty = 0
    unknown_direction = False
    for event in eligible:
        if event["side"] != target_side:
            continue
        price = event["price_tick"]
        kind = event["kind"]
        if price != target_price_tick:
            if (
                price == continuation_price
                and kind == "trade"
                and event["aggressor"] == direction
            ):
                continuation_qty += event["qty"]
            continue

        if kind == "book":
            final_displayed_qty = event["displayed_qty"]
        elif kind == "trade":
            qty = event["qty"]
            aggressor = event["aggressor"]
            if aggressor == direction:
                aggressive_qty += qty
            elif aggressor == "unknown":
                unknown_direction = True
                unknown_qty += qty

            final_displayed_qty = event["displayed_after"]
            remaining = max(0, event["displayed_before"] - qty)
            replenished_qty += max(0, final_displayed_qty - remaining)

    enough_volume = aggressive_qty >= min_aggressive_qty
    enough_replenishment = replenished_qty >= min_replenishment_qty
    absorption_evidence = enough_volume and enough_replenishment and final_displayed_qty > 0

    label = "abstain"
    if unknown_direction:
        reason = "unknown_aggressor_direction"
    elif absorption_evidence and continuation_qty > 0:
        reason = "conflicting_absorption_and_exhaustion_evidence"
    elif absorption_evidence and continuation_qty == 0:
        label = "absorption"
        reason = "replenishment_without_continuation"
    elif (
        enough_volume
        and final_displayed_qty == 0
        and continuation_qty > 0
        and not enough_replenishment
    ):
        label = "exhaustion"
        reason = "depletion_with_continuation"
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
