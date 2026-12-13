# violates: no_duplicate_execution
def solve(events, snapshots, decision_time_ns, mark_tick, max_size_contracts, risk_budget_cents, commission_cents_per_contract_side, slippage_ticks):
    """Defect: counts a replayed fill twice and silently permits an over-sized exit."""
    eligible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    entries = sum(e.get("qty", 0) for e in eligible if e.get("kind") in ("entry_fill", "scale_in"))
    exits = sum(e.get("qty", 0) for e in eligible if e.get("kind") == "partial_exit")
    qty = entries - exits
    return {"status": "complete", "reason": "complete", "disposition": "active" if qty else "flat", "aggregate_exposure_contracts": qty, "partial_exit_count": sum(1 for e in eligible if e.get("kind") == "partial_exit"), "duplicate_count": 0}
