"""Independent implementation of the synthetic conditional statistics."""

from json import dumps


def _abstain(reason):
    return {"status": "abstain", "reason": reason}


def _integer_fields(record, *names):
    return all(type(record.get(name)) is int for name in names)


def _visible_path(episode, horizon):
    path = episode.get("path")
    if not isinstance(path, list):
        raise ValueError("invalid episode path")
    visible = []
    for point in path:
        if not isinstance(point, dict) or not _integer_fields(
            point, "recv_time_ns", "decision_time_ns", "event_time_ns"
        ):
            raise ValueError("invalid point timestamps")
        if (
            max(point["recv_time_ns"], point["decision_time_ns"]) > horizon
            or point["event_time_ns"] <= episode["decision_time_ns"]
        ):
            continue
        if not _integer_fields(point, "step", "price_tick"):
            raise ValueError("invalid path point")
        visible.append(point)
    return sorted(visible, key=lambda point: (
        point["step"], point["event_time_ns"], point["recv_time_ns"],
        point["decision_time_ns"], point["price_tick"],
    ))


def _distribution(values, prefix):
    count = len(values)
    total = sum(values)
    if count:
        ordered = sorted(values)
        quantiles = [ordered[0]]
        for ppm in (250_000, 500_000, 750_000, 1_000_000):
            rank = (ppm * count + 999_999) // 1_000_000
            quantiles.append(ordered[rank - 1])
        spread = ordered[-1] - ordered[0]
        variance_num = count * sum(value * value for value in values) - total * total
    else:
        quantiles = []
        spread = variance_num = 0
    return {
        f"{prefix}_sum": total,
        f"{prefix}_mean_floor": total // count if count else 0,
        f"{prefix}_range": spread,
        f"{prefix}_quantiles": quantiles,
        f"{prefix}_variance_num": variance_num,
    }


def solve(episodes, condition_value, decision_time_ns, rotation_threshold_ticks, min_samples):
    if any(type(value) is not int for value in (
        condition_value, decision_time_ns, rotation_threshold_ticks, min_samples
    )):
        return _abstain("invalid_transition")

    unique = {}
    duplicates = 0
    for episode in episodes:
        if not isinstance(episode, dict) or not _integer_fields(
            episode, "recv_time_ns", "decision_time_ns"
        ):
            return _abstain("invalid_transition")
        if max(episode["recv_time_ns"], episode["decision_time_ns"]) > decision_time_ns:
            continue
        if (
            not _integer_fields(episode, "episode_seq", "event_time_ns", "condition", "entry_tick")
            or not isinstance(episode.get("session_id"), str)
        ):
            return _abstain("invalid_transition")
        try:
            visible = {**episode, "path": _visible_path(episode, decision_time_ns)}
        except ValueError:
            return _abstain("invalid_transition")
        seq = visible["episode_seq"]
        if seq in unique:
            if dumps(unique[seq], sort_keys=True) != dumps(visible, sort_keys=True):
                return _abstain("conflicting_duplicate")
            duplicates += 1
        else:
            unique[seq] = visible

    sessions = set()
    censored = rotations = 0
    mfe_values, mae_values = [], []
    for _, episode in sorted(unique.items()):
        direction = episode.get("direction")
        if (
            episode["condition"] != condition_value
            or type(direction) is not int
            or direction not in (1, -1)
        ):
            continue
        sessions.add(episode["session_id"])
        points = {}
        for point in episode["path"]:
            step = point["step"]
            if step in points:
                if points[step] != point:
                    return _abstain("conflicting_duplicate")
                duplicates += 1
            else:
                points[step] = point
        if not points or any(step != index for index, step in enumerate(points, 1)):
            censored += 1
            continue

        favorable_seen = rotated = False
        mfe = mae = 0
        for point in points.values():
            move = direction * (point["price_tick"] - episode["entry_tick"])
            mfe = max(mfe, move)
            mae = max(mae, -move)
            rotated |= favorable_seen and move <= -rotation_threshold_ticks
            favorable_seen |= move >= rotation_threshold_ticks
        rotations += rotated
        mfe_values.append(mfe)
        mae_values.append(mae)

    count = len(mfe_values)
    if count:
        reason = "complete_statistics"
    else:
        reason = "no_observations" if unique else "no_data"
    return {
        "status": "complete" if count else "abstain",
        "reason": reason,
        "duplicate_count": duplicates,
        "eligible_count": len(unique),
        "censored_count": censored,
        "session_count": len(sessions),
        "sample_count": count,
        "rotation_count": rotations,
        "rotation_rate_ppm": 1_000_000 * rotations // count if count else 0,
        "sample_uncertainty_code": int(not count or count < min_samples),
        "overlap_disclosed": True,
        **_distribution(mfe_values, "mfe"),
        **_distribution(mae_values, "mae"),
        "variance_den": count * count,
    }
