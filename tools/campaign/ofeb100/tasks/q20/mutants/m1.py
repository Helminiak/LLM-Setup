# violates: no_unauthorized_size_increase
def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents, tick_value_cents, commission_cents_per_contract_side, slippage_ticks, max_event_age_ns):
    # Defect: accepts a fill for any order_id without a Flow42 authorization.
    fills = [e for e in events if e.get("kind") == "execution" and e.get("state") == "filled" and e.get("recv_time_ns", 10**9) <= decision_time_ns]
    q = sum(e.get("qty", 0) for e in fills)
    return {"status": "complete", "reason": "complete", "duplicate_count": 0, "last_seq": max([e.get("seq", 0) for e in events] or [0]), "session_count": 1, "disposition": "active" if q else "flat", "position_state": "active" if q else "flat", "position_contracts": q, "target_position_contracts": q, "authorized_order_id": None, "authorized_remaining": 0, "stop_tick": 0, "average_entry_tick_floor": 100, "realized_cents": 0, "net_realized_cents": 0, "commission_cents": 0, "slippage_cents": 0, "unrealized_gross_cents": 0, "remaining_position_risk_cents": 0, "fill_count": len(fills), "emergency_inhibited": False}
