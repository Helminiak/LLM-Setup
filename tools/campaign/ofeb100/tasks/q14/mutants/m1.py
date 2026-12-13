# violates: no_entry_invalid_state
def solve(events, snapshots, decision_time_ns, min_flow_contracts, max_adverse_ticks, min_exit_liquidity_contracts):
    """Defect: treats sell flow as supportive for a long thesis by ignoring thesis direction."""
    eligible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    flow = 0
    side = None
    for e in sorted({e["seq"]: e for e in eligible}.values(), key=lambda x: x["seq"]):
        if e.get("kind") == "thesis_open": side = e.get("thesis_side")
        if e.get("kind") == "trade" and e.get("aggressor") in ("buy", "sell"):
            flow += e["qty"] if e["aggressor"] == "buy" else -e["qty"]
    return {"status": "complete", "reason": "complete", "disposition": "invalidate" if flow <= -min_flow_contracts else "hold", "net_flow_contracts": flow, "invalidation_code": "adverse_flow" if flow <= -min_flow_contracts else "none"}
