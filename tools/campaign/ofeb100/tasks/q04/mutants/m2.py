def assess(events, target_side, target_price_tick, decision_time_ns, min_aggressive_qty, min_replenishment_qty):
    # Plausible evidence defect: unknown aggressor is silently assigned to target direction.
    wanted = "buy" if target_side == "A" else "sell"; a = r = c = u = 0; f = 0
    for e in sorted([e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns], key=lambda e: e.get("event_time_ns", 0)):
        if e.get("kind") == "book" and e.get("side") == target_side and e.get("price_tick") == target_price_tick: f = e["displayed_qty"]
        if e.get("kind") == "trade" and e.get("price_tick") == target_price_tick and e.get("aggressor") in (wanted, "unknown"):
            a += e["qty"]; r += max(0, e.get("displayed_after", 0) - max(0, e.get("displayed_before", 0) - e["qty"])); f = e.get("displayed_after", f)
        if e.get("kind") == "trade" and e.get("price_tick") == (target_price_tick + 1 if target_side == "A" else target_price_tick - 1) and e.get("aggressor") == wanted: c += e["qty"]
    label = "exhaustion" if a >= min_aggressive_qty and f == 0 and c else "abstain"
    return {"label": label, "reason": "level_consumed_with_continuation" if label == "exhaustion" else "insufficient_evidence", "aggressive_qty": a, "replenished_qty": r, "continuation_qty": c, "unknown_qty": 0, "final_displayed_qty": f}
