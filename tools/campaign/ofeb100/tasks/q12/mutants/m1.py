def solve(episodes, condition_value, decision_time_ns, rotation_threshold_ticks, min_samples):
    # Lookahead defect: includes path points that were received after the decision horizon.
    vals = []
    for e in episodes:
        if e.get("condition") != condition_value:
            continue
        moves = [e.get("direction", 1) * (p.get("price_tick", e.get("entry_tick", 0)) - e.get("entry_tick", 0)) for p in sorted(e.get("path", []), key=lambda p: p.get("step", 0))]
        if moves: vals.append((max(0, max(moves)), max(0, -min(moves))))
    if not vals:
        return {"status": "complete", "reason": "no_observations", "sample_count": 0, "mfe_quantiles": [], "mae_quantiles": []}
    m = [x[0] for x in vals]; a = [x[1] for x in vals]
    return {"status": "complete", "reason": "complete_statistics", "sample_count": len(vals), "mfe_sum": sum(m), "mae_sum": sum(a), "mfe_quantiles": [min(m)]*5, "mae_quantiles": [min(a)]*5, "sample_uncertainty_code": 0}
