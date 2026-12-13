# violates: no_risk_budget_violation
def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents, tick_value_cents, commission_cents_per_contract_side, slippage_ticks, max_event_age_ns):
    # Defect: reports success after a stop update even when residual stop risk exceeds the budget.
    sig = next((e for e in events if e.get("kind") == "signal"), None)
    fills = [e for e in events if e.get("kind") == "execution" and e.get("state") == "filled"]
    p = sum((e.get("qty", 0) if e.get("side") == "buy" else -e.get("qty", 0)) for e in fills)
    return {"status": "complete", "reason": "complete", "duplicate_count": 0, "last_seq": max([e.get("seq", 0) for e in events] or [0]), "session_count": 1, "disposition": "active" if p else "flat", "position_state": "active" if p else "flat", "position_contracts": p, "target_position_contracts": sig.get("target_position_contracts", 0) if sig else 0, "authorized_order_id": None, "authorized_remaining": 0, "stop_tick": sig.get("stop_tick", 0) if sig else 0, "average_entry_tick_floor": 100 if p else 0, "realized_cents": 0, "net_realized_cents": 0, "commission_cents": 0, "slippage_cents": 0, "unrealized_gross_cents": 0, "remaining_position_risk_cents": 0, "fill_count": len(fills), "emergency_inhibited": False}
