# violates: no_risk_budget_violation
def solve(events, snapshots, decision_time_ns, mark_tick, max_size_contracts, risk_budget_cents, commission_cents_per_contract_side, slippage_ticks):
    """Defect: ignores the supplied risk budget after accepting an active fill."""
    eligible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns
                and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    qty = sum(e.get("qty", 0) for e in eligible if e.get("kind") in ("entry_fill", "scale_in"))
    return {"status": "complete", "reason": "complete", "disposition": "active" if qty else "flat",
            "position_state": "active" if qty else "flat", "aggregate_exposure_contracts": qty,
            "remaining_position_risk_cents": 0}
