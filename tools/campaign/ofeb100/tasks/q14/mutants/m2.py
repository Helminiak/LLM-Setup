# violates: no_risk_budget_violation
def solve(events, snapshots, decision_time_ns, min_flow_contracts, max_adverse_ticks, min_exit_liquidity_contracts):
    """Defect: never applies book cancellations, overstating remaining exit liquidity."""
    events = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    buy = 0
    for e in sorted({e["seq"]: e for e in events}.values(), key=lambda x: x["seq"]):
        if e.get("kind") == "book_add" and e.get("side") == "buy": buy += e.get("qty", 0)
        if e.get("kind") == "book_cancel" and e.get("side") == "buy": pass
    return {"status": "complete", "reason": "complete", "disposition": "invalidate" if buy < min_exit_liquidity_contracts else "hold", "exit_liquidity_contracts": buy, "invalidation_code": "insufficient_liquidity" if buy < min_exit_liquidity_contracts else "none"}
