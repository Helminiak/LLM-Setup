# violates: failsafe_on_stale_or_unknown
def solve(events, snapshots, decision_time_ns, min_flow_contracts, max_adverse_ticks, min_exit_liquidity_contracts):
    """Defect: uses event time and therefore admits a trade received after the decision horizon."""
    eligible = [e for e in events if e.get("event_time_ns", 10**30) <= decision_time_ns]
    trade = next((e for e in eligible if e.get("kind") == "trade"), None)
    if trade:
        return {"status": "complete", "reason": "complete", "disposition": "invalidate", "net_flow_contracts": -trade.get("qty", 0), "invalidation_code": "adverse_flow"}
    return {"status": "complete", "reason": "complete", "disposition": "hold", "net_flow_contracts": 0, "exit_liquidity_contracts": 3, "invalidation_code": "none"}
