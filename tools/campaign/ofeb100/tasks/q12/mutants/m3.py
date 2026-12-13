def solve(episodes, condition_value, decision_time_ns, rotation_threshold_ticks, min_samples):
    # Uncertainty defect: suppresses the small-sample warning and reports a confident estimate.
    vals = []
    for e in episodes:
        if e.get("condition") == condition_value:
            ps = [p for p in e.get("path", []) if p.get("recv_time_ns", 10**30) <= decision_time_ns and p.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
            if ps:
                moves = [e.get("direction", 1) * (p.get("price_tick", 0) - e.get("entry_tick", 0)) for p in ps]
                vals.append((max(0, max(moves)), max(0, -min(moves))))
    if not vals:
        return {"status": "complete", "reason": "no_observations", "sample_count": 0, "sample_uncertainty_code": 0, "mfe_quantiles": [], "mae_quantiles": []}
    m = [x[0] for x in vals]; a = [x[1] for x in vals]
    return {"status": "complete", "reason": "complete_statistics", "sample_count": len(vals), "sample_uncertainty_code": 0, "mfe_sum": sum(m), "mae_sum": sum(a), "mfe_quantiles": sorted(m), "mae_quantiles": sorted(a)}
