"""Independent implementation of the synthetic q12 statistics protocol."""

from json import dumps


_PPM = 1_000_000
_PROBABILITIES = (0, 250_000, 500_000, 750_000, _PPM)


def _abstain(reason):
    return {"status": "abstain", "reason": reason}


def _visible_records(records, horizon, *, after=None):
    visible = []
    malformed = False
    for record in records:
        if not isinstance(record, dict):
            malformed = True
            continue
        receive = record.get("recv_time_ns")
        decision = record.get("decision_time_ns")
        event_time = record.get("event_time_ns")
        if any(type(time) is int and time > horizon for time in (receive, decision)):
            continue
        if after is not None and type(event_time) is int and event_time <= after:
            continue
        if (type(receive) is not int or type(decision) is not int
                or (after is not None and type(event_time) is not int)):
            malformed = True
            continue
        visible.append(record)
    return visible, malformed


def _deduplicate(records, key):
    by_key = {}
    unkeyed = []
    duplicates = 0
    for record in records:
        number = record.get(key)
        if type(number) is not int:
            unkeyed.append(record)
        elif number not in by_key:
            by_key[number] = record
        elif dumps(record, sort_keys=True) == dumps(by_key[number], sort_keys=True):
            duplicates += 1
        else:
            return None, 0, False
    return [by_key[number] for number in sorted(by_key)] + unkeyed, duplicates, bool(unkeyed)


def _distribution(name, values):
    count = len(values)
    total = sum(values)
    if count:
        ordered = sorted(values)
        quantiles = []
        for probability in _PROBABILITIES:
            rank = max(1, (probability * count + _PPM - 1) // _PPM)
            quantiles.append(ordered[rank - 1])
        spread = ordered[-1] - ordered[0]
        mean = total // count
    else:
        quantiles = []
        spread = mean = 0
    return {
        f"{name}_sum": total,
        f"{name}_mean_floor": mean,
        f"{name}_range": spread,
        f"{name}_quantiles": quantiles,
        f"{name}_variance_num": count * sum(value * value for value in values) - total * total,
    }


def _rotated(moves, threshold):
    favorable_seen = False
    for move in moves:
        if favorable_seen and move <= -threshold:
            return True
        favorable_seen |= move >= threshold
    return False


def solve(episodes, condition_value, decision_time_ns, rotation_threshold_ticks, min_samples):
    """Compute one conditional distribution over causally observed paths."""
    visible, malformed = _visible_records(episodes, decision_time_ns)
    if not visible and not malformed:
        return _abstain("no_data")
    unique, duplicates, bad_sequence = _deduplicate(visible, "episode_seq")
    if unique is None:
        return _abstain("conflicting_duplicate")
    malformed |= bad_sequence

    sessions = set()
    mfes = []
    maes = []
    rotations = censored = 0
    for episode in unique:
        condition = episode.get("condition")
        direction = episode.get("direction")
        entry = episode.get("entry_tick")
        session = episode.get("session_id")
        path = episode.get("path")
        if (type(episode.get("event_time_ns")) is not int
                or type(condition) is not int or type(direction) is not int
                or type(entry) is not int or not isinstance(session, str)
                or not isinstance(path, list)):
            malformed = True

        if (type(condition) is not int or condition != condition_value
                or type(direction) is not int or direction not in (-1, 1)
                or not isinstance(path, list)):
            continue
        if isinstance(session, str):
            sessions.add(session)

        points, bad_timing = _visible_records(
            path, decision_time_ns, after=episode["decision_time_ns"],
        )
        ordered, repeated_steps, bad_step = _deduplicate(points, "step")
        if ordered is None:
            return _abstain("conflicting_duplicate")
        duplicates += repeated_steps
        bad_price = any(type(point.get("price_tick")) is not int for point in ordered)
        if bad_timing or bad_step or bad_price:
            malformed = True
            continue
        if not ordered or any(point["step"] != index for index, point in enumerate(ordered, 1)):
            censored += 1
            continue
        if type(entry) is not int:
            continue

        moves = [direction * (point["price_tick"] - entry) for point in ordered]
        mfes.append(max(0, max(moves)))
        maes.append(max(0, -min(moves)))
        rotations += _rotated(moves, rotation_threshold_ticks)

    if malformed:
        return _abstain("invalid_transition")

    count = len(mfes)
    return {
        "status": "complete",
        "reason": "complete_statistics" if count else "no_observations",
        "duplicate_count": duplicates,
        "eligible_count": len(unique),
        "censored_count": censored,
        "session_count": len(sessions),
        "sample_count": count,
        "rotation_count": rotations,
        "rotation_rate_ppm": _PPM * rotations // count if count else 0,
        "sample_uncertainty_code": int(count == 0 or count < min_samples),
        "overlap_disclosed": True,
        **_distribution("mfe", mfes),
        **_distribution("mae", maes),
        "variance_den": count * count,
    }
