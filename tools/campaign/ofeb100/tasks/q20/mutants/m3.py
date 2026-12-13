# violates: emergency_inhibition
def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents, tick_value_cents, commission_cents_per_contract_side, slippage_ticks, max_event_age_ns):
    # Defect: processes executions after an emergency stop and late receive-time evidence.
    evs = sorted(events, key=lambda e: e.get("seq", 0))
    fills = [e for e in evs if e.get("kind") == "execution" and e.get("state") == "filled"]
    q = sum(e.get("qty", 0) for e in fills)
    return {"status": "complete", "reason": "complete", "duplicate_count": 0, "last_seq": evs[-1].get("seq", 0) if evs else 0, "session_count": 1, "disposition": "active" if q else "flat", "position_state": "active" if q else "flat", "position_contracts": q, "target_position_contracts": q, "authorized_order_id": None, "authorized_remaining": 0, "stop_tick": 0, "average_entry_tick_floor": 100 if q else 0, "realized_cents": 0, "net_realized_cents": 0, "commission_cents": 0, "slippage_cents": 0, "unrealized_gross_cents": 0, "remaining_position_risk_cents": 0, "fill_count": len(fills), "emergency_inhibited": False}
