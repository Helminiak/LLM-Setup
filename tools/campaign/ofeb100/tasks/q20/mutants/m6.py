# violates: partial_fill_correctness
def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents, tick_value_cents, commission_cents_per_contract_side, slippage_ticks, max_event_age_ns):
    qty = sum(e.get("qty", 0) for e in events if e.get("kind") == "execution" and e.get("state") == "filled")
    return {"status": "complete", "reason": "complete", "position_contracts": qty + 1,
            "last_seq": max([e.get("seq", 0) for e in events] or [0])}
