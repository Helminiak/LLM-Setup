# violates: no_unauthorized_size_increase
def solve(events, snapshots, decision_time_ns, mark_tick, max_size_contracts, risk_budget_cents, commission_cents_per_contract_side, slippage_ticks):
    """Defect: accepts a scale-in beyond the authorized maximum and reports the enlarged position."""
    eligible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    qty = sum(e.get("qty", 0) for e in eligible if e.get("kind") in ("entry_fill", "scale_in"))
    if any(e.get("kind") == "scale_in" for e in eligible) and qty > max_size_contracts:
        return {"status": "complete", "reason": "complete", "disposition": "active", "aggregate_exposure_contracts": qty}
    return {"status": "abstain", "reason": "invalid_transition", "disposition": "abstain"}
