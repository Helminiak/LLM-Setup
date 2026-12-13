# violates: failsafe_on_stale_or_unknown
def solve(events, snapshots, decision_time_ns, mark_tick, max_size_contracts, risk_budget_cents, commission_cents_per_contract_side, slippage_ticks):
    """Defect: admits events by event time and treats a stop at entry as zero residual risk."""
    eligible = [e for e in events if e.get("event_time_ns", 10**30) <= decision_time_ns]
    qty = sum(e.get("qty", 0) for e in eligible if e.get("kind") in ("entry_fill", "scale_in")) - sum(e.get("qty", 0) for e in eligible if e.get("kind") == "partial_exit")
    if any(e.get("kind") == "scale_in" for e in eligible) and qty > max_size_contracts:
        return {"status": "complete", "reason": "complete", "disposition": "active", "aggregate_exposure_contracts": qty, "remaining_position_risk_cents": 0}
    return {"status": "complete", "reason": "complete", "disposition": "active", "aggregate_exposure_contracts": qty, "remaining_position_risk_cents": 0}
