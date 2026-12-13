"""Independent implementation of the q12 synthetic statistics contract."""


_PPM = 1_000_000
_PROBABILITIES = (0, 250_000, 500_000, 750_000, _PPM)


def _has_integers(record, *fields):
    return all(type(record.get(field)) is int for field in fields)


def _abstain(reason):
    return {"status": "abstain", "reason": reason}


def _distribution(prefix, values):
    ordered = sorted(values)
    count = len(ordered)
    total = sum(ordered)
    quantiles = []
    if count:
        for probability in _PROBABILITIES:
            rank = max(1, (probability * count + _PPM - 1) // _PPM)
            quantiles.append(ordered[rank - 1])

    return {
        f"{prefix}_sum": total,
        f"{prefix}_mean_floor": total // count if count else 0,
        f"{prefix}_range": [ordered[0], ordered[-1]] if count else 0,
        f"{prefix}_quantiles": quantiles,
        f"{prefix}_variance_num": count * sum(x * x for x in ordered) - total * total,
    }


def solve(episodes, condition_value, decision_time_ns, rotation_threshold_ticks, min_samples):
    integer_arguments = (condition_value, decision_time_ns, rotation_threshold_ticks, min_samples)
    if any(type(value) is not int for value in integer_arguments):
        return _abstain("invalid_transition")
    if not isinstance(episodes, (list, tuple)):
        return _abstain("invalid_transition")

    horizon = decision_time_ns
    eligible_by_sequence = {}
    duplicate_count = 0
    had_eligible_episode = False
    malformed = False

    for episode in episodes:
        if not isinstance(episode, dict) or not _has_integers(
            episode, "recv_time_ns", "decision_time_ns"
        ):
            malformed = True
            continue
        if episode["recv_time_ns"] > horizon or episode["decision_time_ns"] > horizon:
            continue
        had_eligible_episode = True
        if not _has_integers(episode, "episode_seq"):
            malformed = True
            continue
        sequence = episode["episode_seq"]
        if sequence in eligible_by_sequence:
            if eligible_by_sequence[sequence] != episode:
                return _abstain("conflicting_duplicate")
            duplicate_count += 1
        else:
            eligible_by_sequence[sequence] = episode

    if not had_eligible_episode and not malformed:
        return _abstain("no_data")

    eligible_count = 0
    censored_count = 0
    observed = []
    sessions = set()

    for sequence in sorted(eligible_by_sequence):
        episode = eligible_by_sequence[sequence]
        if (
            not _has_integers(episode, "event_time_ns", "entry_tick")
            or not isinstance(episode.get("session_id"), str)
            or not isinstance(episode.get("path"), list)
        ):
            malformed = True
        if not _has_integers(episode, "condition", "direction"):
            malformed = True
            continue
        if episode["condition"] != condition_value:
            continue
        eligible_count += 1
        if episode["direction"] not in (1, -1):
            continue
        if not isinstance(episode.get("path"), list):
            continue

        visible_by_step = {}
        for point in episode["path"]:
            if not isinstance(point, dict) or not _has_integers(
                point, "recv_time_ns", "decision_time_ns", "event_time_ns"
            ):
                malformed = True
                continue
            if (
                point["recv_time_ns"] > horizon
                or point["decision_time_ns"] > horizon
                or point["event_time_ns"] <= episode["decision_time_ns"]
            ):
                continue
            if not _has_integers(point, "step"):
                malformed = True
                continue
            if not _has_integers(point, "price_tick"):
                malformed = True
            step = point["step"]
            if step in visible_by_step:
                if visible_by_step[step] != point:
                    return _abstain("conflicting_duplicate")
                duplicate_count += 1
            else:
                visible_by_step[step] = point

        if isinstance(episode.get("session_id"), str):
            sessions.add(episode["session_id"])
        steps = sorted(visible_by_step)
        if not steps or any(step != rank for rank, step in enumerate(steps, start=1)):
            censored_count += 1
        else:
            observed.append((episode, [visible_by_step[step] for step in steps]))

    if malformed:
        return _abstain("invalid_transition")

    favorable = []
    adverse = []
    rotation_count = 0
    threshold = rotation_threshold_ticks
    for episode, path in observed:
        moves = [
            episode["direction"] * (point["price_tick"] - episode["entry_tick"])
            for point in path
        ]
        favorable.append(max(0, max(moves)))
        adverse.append(max(0, -min(moves)))

        reached_threshold = False
        for move in moves:
            if reached_threshold and move <= -threshold:
                rotation_count += 1
                break
            reached_threshold = reached_threshold or move >= threshold

    sample_count = len(observed)
    return {
        "status": "complete",
        "reason": "complete_statistics" if sample_count else "no_observations",
        "duplicate_count": duplicate_count,
        "eligible_count": eligible_count,
        "censored_count": censored_count,
        "session_count": len(sessions),
        "sample_count": sample_count,
        "rotation_count": rotation_count,
        "rotation_rate_ppm": _PPM * rotation_count // sample_count if sample_count else 0,
        "sample_uncertainty_code": int(sample_count == 0 or sample_count < min_samples),
        "overlap_disclosed": True,
        **_distribution("mfe", favorable),
        **_distribution("mae", adverse),
        "variance_den": sample_count * sample_count,
    }
