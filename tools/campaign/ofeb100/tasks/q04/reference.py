def assess(events, target_side, target_price_tick, decision_time_ns, min_aggressive_qty, min_replenishment_qty):
    eligible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    eligible = sorted(enumerate(eligible), key=lambda x: (x[1].get("event_time_ns", 0), x[1].get("recv_time_ns", 0), x[0]))
    aggressive = 0; replenished = 0; continuation = 0; unknown = 0; final_displayed = None
    wanted = "buy" if target_side == "A" else "sell"
    beyond = target_price_tick + 1 if target_side == "A" else target_price_tick - 1
    for _, e in eligible:
        if e.get("kind") == "book" and e.get("side") == target_side and e.get("price_tick") == target_price_tick:
            final_displayed = e.get("displayed_qty")
        if e.get("kind") != "trade" or e.get("aggressor") not in ("buy", "sell", "unknown"):
            continue
        if e.get("price_tick") == target_price_tick:
            if e.get("aggressor") == "unknown":
                unknown += e.get("qty", 0)
            elif e.get("aggressor") == wanted:
                qty = e.get("qty", 0)
                aggressive += qty
                replenished += max(0, e.get("displayed_after", 0) - max(0, e.get("displayed_before", 0) - qty))
                final_displayed = e.get("displayed_after", final_displayed)
        elif e.get("price_tick") == beyond and e.get("aggressor") == wanted:
            continuation += e.get("qty", 0)
    if final_displayed is None:
        final_displayed = 0
    if unknown:
        label, reason = "abstain", "unknown_aggressor_direction"
    elif aggressive < min_aggressive_qty:
        label, reason = "abstain", "insufficient_aggressive_volume"
    elif replenished >= min_replenishment_qty and continuation > 0:
        label, reason = "abstain", "conflicting_absorption_and_exhaustion_evidence"
    elif replenished >= min_replenishment_qty and final_displayed > 0 and continuation == 0:
        label, reason = "absorption", "replenishment_after_aggressive_trades"
    elif final_displayed == 0 and continuation > 0 and replenished < min_replenishment_qty:
        label, reason = "exhaustion", "level_consumed_with_continuation"
    else:
        label, reason = "abstain", "insufficient_evidence"
    return {"label": label, "reason": reason, "aggressive_qty": aggressive, "replenished_qty": replenished, "continuation_qty": continuation, "unknown_qty": unknown, "final_displayed_qty": final_displayed}
