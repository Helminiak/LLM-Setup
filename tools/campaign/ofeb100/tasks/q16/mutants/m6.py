# violates: partial_fill_correctness
def solve(events, snapshots, decision_time_ns, mark_tick, max_size_contracts, risk_budget_cents, commission_cents_per_contract_side, slippage_ticks):
    """Defect: treats every partial exit as if it removed the entire FIFO position."""
    eligible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns
                and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    entries = sum(e.get("qty", 0) for e in eligible if e.get("kind") in ("entry_fill", "scale_in"))
    exited = entries if any(e.get("kind") == "partial_exit" for e in eligible) else 0
    return {"status": "complete", "reason": "complete", "disposition": "active" if entries - exited else "flat",
            "position_state": "active" if entries - exited else "flat", "aggregate_exposure_contracts": entries - exited,
            "partial_exit_count": sum(1 for e in eligible if e.get("kind") == "partial_exit")}
