# violates: no_duplicate_execution
def solve(events, snapshots, decision_time_ns, min_flow_contracts, max_adverse_ticks, min_exit_liquidity_contracts):
    eligible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns
                and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    # Defect: identical replayed sequence is processed as fresh evidence.
    trades = [e for e in eligible if e.get("kind") == "trade"]
    flow = sum((e.get("qty", 0) if e.get("aggressor") == "buy" else -e.get("qty", 0)) for e in trades)
    return {"status": "complete", "reason": "complete", "disposition": "invalidate" if flow <= -min_flow_contracts else "hold",
            "duplicate_count": 0, "last_seq": max((e.get("seq", 0) for e in eligible), default=None),
            "net_flow_contracts": flow, "invalidation_code": "adverse_flow" if flow <= -min_flow_contracts else "none"}
