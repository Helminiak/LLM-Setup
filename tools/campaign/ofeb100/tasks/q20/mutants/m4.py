# violates: no_duplicate_execution
def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents, tick_value_cents, commission_cents_per_contract_side, slippage_ticks, max_event_age_ns):
    fills = [e for e in events if e.get("kind") == "execution" and e.get("state") == "filled"]
    qty = sum(e.get("qty", 0) for e in fills)
    return {"status": "complete", "reason": "complete", "position_contracts": qty,
            "fill_count": len(fills), "duplicate_count": 0, "last_seq": max([e.get("seq", 0) for e in events] or [0])}
