def _base(status, reason, duplicate_count=0, eligible_count=0, censored_count=0, session_count=0):
    return {"status": status, "reason": reason, "duplicate_count": duplicate_count,
            "eligible_count": eligible_count, "censored_count": censored_count,
            "session_count": session_count, "sample_count": 0, "rotation_count": 0,
            "rotation_rate_ppm": 0, "sample_uncertainty_code": 1, "overlap_disclosed": True,
            "mfe_sum": 0, "mae_sum": 0, "mfe_mean_floor": 0, "mae_mean_floor": 0,
            "mfe_range": [], "mae_range": [], "mfe_quantiles": [], "mae_quantiles": [],
            "mfe_variance_num": 0, "mae_variance_num": 0, "variance_den": 0}


def _quantiles(values):
    values = sorted(values)
    n = len(values)
    out = []
    for ppm in (0, 250000, 500000, 750000, 1000000):
        if ppm == 0:
            out.append(values[0])
        else:
            rank = (ppm * n + 1000000 - 1) // 1000000
            out.append(values[rank - 1])
    return out


def solve(episodes, condition_value, decision_time_ns, rotation_threshold_ticks, min_samples):
    eligible = [e for e in episodes if e.get("recv_time_ns", 10**30) <= decision_time_ns
                and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    if not eligible:
        return _base("abstain", "no_data")
    by_seq = {}
    duplicate_count = 0
    for e in eligible:
        seq = e.get("episode_seq")
        if not isinstance(seq, int) or isinstance(seq, bool):
            return {"status": "abstain", "reason": "invalid_transition"}
        if seq in by_seq:
            if by_seq[seq] != e:
                return {"status": "abstain", "reason": "conflicting_duplicate"}
            duplicate_count += 1
        else:
            by_seq[seq] = e
    ordered = sorted(by_seq.values(), key=lambda e: e["episode_seq"])
    selected = [e for e in ordered if e.get("condition") == condition_value]
    sessions = {e.get("session_id") for e in selected}
    censored = 0
    mfe_values, mae_values = [], []
    rotations = 0
    for e in selected:
        if e.get("direction") not in (1, -1) or not isinstance(e.get("entry_tick"), int):
            return {"status": "abstain", "reason": "invalid_transition"}
        points = []
        point_by_step = {}
        episode_decision = e.get("decision_time_ns", -1)
        observation_end = min(decision_time_ns, episode_decision + 900 * 10**9)
        for p in e.get("path", []):
            if (p.get("recv_time_ns", 10**30) > decision_time_ns
                    or p.get("decision_time_ns", decision_time_ns) > decision_time_ns
                    or p.get("event_time_ns", -1) <= episode_decision
                    or p.get("event_time_ns", -1) > observation_end):
                continue
            step = p.get("step")
            if not isinstance(step, int) or isinstance(step, bool) or not isinstance(p.get("price_tick"), int):
                return {"status": "abstain", "reason": "invalid_transition"}
            if step in point_by_step:
                if point_by_step[step] != p:
                    return {"status": "abstain", "reason": "conflicting_duplicate"}
                duplicate_count += 1
            else:
                point_by_step[step] = p
        points = [point_by_step[k] for k in sorted(point_by_step)]
        if not points or [p["step"] for p in points] != list(range(1, points[-1]["step"] + 1)):
            censored += 1
            continue
        moves = [e["direction"] * (p["price_tick"] - e["entry_tick"]) for p in points]
        mfe = max(0, max(moves))
        mae = max(0, -min(moves))
        mfe_values.append(mfe)
        mae_values.append(mae)
        if any(moves[i] >= rotation_threshold_ticks and any(moves[j] <= -rotation_threshold_ticks for j in range(i + 1, len(moves))) for i in range(len(moves))):
            rotations += 1
    n = len(mfe_values)
    out = _base("complete", "complete_statistics", duplicate_count, len(selected), censored, len(sessions))
    if n == 0:
        out["reason"] = "no_observations"
        return out
    ms = sum(mfe_values); ads = sum(mae_values)
    out.update({"sample_count": n, "rotation_count": rotations, "rotation_rate_ppm": (1000000 * rotations) // n,
                "sample_uncertainty_code": 1 if n < min_samples else 0, "mfe_sum": ms, "mae_sum": ads,
                "mfe_mean_floor": ms // n, "mae_mean_floor": ads // n, "mfe_range": [min(mfe_values), max(mfe_values)],
                "mae_range": [min(mae_values), max(mae_values)], "mfe_quantiles": _quantiles(mfe_values),
                "mae_quantiles": _quantiles(mae_values), "mfe_variance_num": n * sum(x*x for x in mfe_values) - ms * ms,
                "mae_variance_num": n * sum(x*x for x in mae_values) - ads * ads, "variance_den": n * n})
    return out
