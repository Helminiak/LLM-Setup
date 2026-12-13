def solve(events, snapshots, decision_time_ns, latency_ns, mark_tick, tick_value_cents, commission_cents_per_contract_side, slippage_ticks):
    # Defect: uses every received event, including evidence that arrived after the decision horizon.
    evs = sorted(events, key=lambda e: e.get("seq", 0))
    subs = sum(e.get("qty", 0) for e in evs if e.get("kind") == "submit")
    fills = sum(e.get("qty", 0) for e in evs if e.get("kind") == "trade")
    fills = min(subs, fills)
    return {"status": "complete", "reason": "complete", "duplicate_count": 0, "last_seq": evs[-1].get("seq", 0) if evs else 0, "session_count": 1, "submitted_contracts": subs, "filled_contracts": fills, "fill_count": fills, "remaining_contracts": subs - fills, "cancelled_contracts": 0, "buy_filled_contracts": fills, "sell_filled_contracts": 0, "position_contracts": fills, "queue_wait_contracts": 0, "gross_cashflow_cents": -fills * 100 * tick_value_cents, "commission_cents": fills * commission_cents_per_contract_side, "slippage_cents": fills * slippage_ticks * tick_value_cents, "gross_mark_value_cents": fills * mark_tick * tick_value_cents, "gross_pnl_cents": fills * (mark_tick - 100) * tick_value_cents, "net_pnl_cents": 0, "net_expectancy_cents_per_submitted_contract": 0}
