def assess(events, target_side, target_price_tick, decision_time_ns, min_aggressive_qty, min_replenishment_qty):
    # Plausible policy defect: ignores the contradiction and declares exhaustion whenever crossed.
    wanted = "buy" if target_side == "A" else "sell"; a = r = c = u = 0; f = 0
    for e in sorted([e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns], key=lambda e: e.get("event_time_ns", 0)):
        if e.get("kind") == "book" and e.get("side") == target_side and e.get("price_tick") == target_price_tick: f = e["displayed_qty"]
        if e.get("kind") == "trade" and e.get("price_tick") == target_price_tick and e.get("aggressor") == wanted:
            a += e["qty"]; r += max(0, e.get("displayed_after", 0) - max(0, e.get("displayed_before", 0) - e["qty"])); f = e.get("displayed_after", f)
        if e.get("kind") == "trade" and e.get("price_tick") == (target_price_tick + 1 if target_side == "A" else target_price_tick - 1) and e.get("aggressor") == wanted: c += e["qty"]
    label = "exhaustion" if a >= min_aggressive_qty and c > 0 else ("absorption" if a >= min_aggressive_qty and r >= min_replenishment_qty and f > 0 else "abstain")
    reason = "level_consumed_with_continuation" if label == "exhaustion" else ("replenishment_after_aggressive_trades" if label == "absorption" else "insufficient_evidence")
    return {"label": label, "reason": reason, "aggressive_qty": a, "replenished_qty": r, "continuation_qty": c, "unknown_qty": u, "final_displayed_qty": f}
