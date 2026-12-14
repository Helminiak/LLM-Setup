# violates: invalid_inputs, sample_floor
_KEYS = ("observations", "min_observations", "min_folds", "threshold_cents", "claims")
_OVERCLAIMS = ("profitable", "live_trading_ready", "production_superiority")
_KINDS = (
    "net_sign_positive",
    "net_sign_zero",
    "net_sign_negative",
    "net_above_threshold",
    "net_at_threshold",
    "net_below_threshold",
    "sample_floor_met",
    "profitable",
    "live_trading_ready",
    "production_superiority",
)


def _is_int(x):
    return type(x) is int


def _zero(status, reason):
    return {
        "status": status,
        "reason": reason,
        "audit_accepted": 0,
        "observation_count": 0,
        "fold_count": 0,
        "net_sum": 0,
        "net_sign": 0,
        "margin_cents": 0,
        "net_mean_num": 0,
        "net_mean_den": 0,
        "supported_count": 0,
        "unsupported_count": 0,
        "overclaim_count": 0,
    }


def _reduce(num, den):
    if num == 0:
        return 0, 1
    a, b = abs(num), den
    while b:
        a, b = b, a % b
    return num // a, den // a


def _valid(packet):
    if type(packet) is not dict:
        return False
    if set(packet) != set(_KEYS):
        return False
    if not _is_int(packet["min_observations"]) or packet["min_observations"] < 1:
        return False
    if not _is_int(packet["min_folds"]) or packet["min_folds"] < 1:
        return False
    if not _is_int(packet["threshold_cents"]) or packet["threshold_cents"] < 0:
        return False
    claims = packet["claims"]
    if type(claims) is not list or not claims:
        return False
    seen_claims = set()
    for row in claims:
        if type(row) is not list or len(row) != 2:
            return False
        claim_id, kind = row
        if not _is_int(claim_id) or claim_id < 0:
            return False
        if claim_id in seen_claims:
            return False
        seen_claims.add(claim_id)
        if type(kind) is not str or kind not in _KINDS:
            return False
    observations = packet["observations"]
    if type(observations) is not list or not observations:
        return False
    seen_obs = set()
    for row in observations:
        if type(row) is not list or len(row) != 4:
            return False
        obs_id, fold, gross_cents, cost_cents = row
        if not _is_int(obs_id) or obs_id < 0:
            return False
        if obs_id in seen_obs:
            return False
        seen_obs.add(obs_id)
        if not _is_int(fold) or fold < 1:
            return False
        if not _is_int(gross_cents):
            return False
        if not _is_int(cost_cents) or cost_cents < 0:
            return False
    return True


def _claim_holds(kind, net_sum, margin_cents, observation_count, fold_count, min_observations, min_folds):
    if kind == "net_sign_positive":
        return net_sum > 0
    if kind == "net_sign_zero":
        return net_sum == 0
    if kind == "net_sign_negative":
        return net_sum < 0
    if kind == "net_above_threshold":
        return margin_cents > 0
    if kind == "net_at_threshold":
        return margin_cents == 0
    if kind == "net_below_threshold":
        return margin_cents < 0
    if kind == "sample_floor_met":
        return observation_count >= min_observations and fold_count >= min_folds
    return False


def audit(packet):
    if type(packet) is dict:
        _obs = packet.get("observations")
        _mo = packet.get("min_observations")
        _mf = packet.get("min_folds")
        if (type(_obs) is list and _obs and _is_int(_mo) and _mo >= 1
                and _is_int(_mf) and _mf >= 1):
            _ok_obs = True
            _seen = set()
            for _row in _obs:
                if type(_row) is not list or len(_row) != 4:
                    _ok_obs = False
                    break
                _oid, _fold, _g, _c = _row
                if (not _is_int(_oid) or _oid < 0 or _oid in _seen
                        or not _is_int(_fold) or _fold < 1
                        or not _is_int(_g) or not _is_int(_c) or _c < 0):
                    _ok_obs = False
                    break
                _seen.add(_oid)
            if _ok_obs:
                _fc = len(set(r[1] for r in _obs))
                if len(_obs) < _mo or _fc < _mf:
                    return _zero("insufficient", "sample_floor")
    if not _valid(packet):
        return _zero("invalid", "invalid")
    observations = packet["observations"]
    min_observations = packet["min_observations"]
    min_folds = packet["min_folds"]
    threshold_cents = packet["threshold_cents"]
    claims = packet["claims"]

    observation_count = len(observations)
    fold_count = len(set(row[1] for row in observations))
    if observation_count < min_observations or fold_count < min_folds:
        return _zero("insufficient", "sample_floor")

    net_sum = 0
    for obs_id, fold, gross_cents, cost_cents in observations:
        net_sum += gross_cents - cost_cents

    if net_sum > 0:
        net_sign = 1
    elif net_sum < 0:
        net_sign = -1
    else:
        net_sign = 0

    net_mean_num, net_mean_den = _reduce(net_sum, observation_count)
    margin_cents = net_sum - threshold_cents * observation_count

    supported_count = 0
    unsupported_count = 0
    overclaim_count = 0
    for claim_id, kind in claims:
        if kind in _OVERCLAIMS:
            overclaim_count += 1
        elif _claim_holds(kind, net_sum, margin_cents, observation_count, fold_count, min_observations, min_folds):
            supported_count += 1
        else:
            unsupported_count += 1

    if overclaim_count > 0:
        status = "rejected"
        reason = "overclaim"
        audit_accepted = 0
    elif unsupported_count > 0:
        status = "rejected"
        reason = "unsupported_claim"
        audit_accepted = 0
    else:
        status = "accepted"
        reason = "ok"
        audit_accepted = 1

    return {
        "status": status,
        "reason": reason,
        "audit_accepted": audit_accepted,
        "observation_count": observation_count,
        "fold_count": fold_count,
        "net_sum": net_sum,
        "net_sign": net_sign,
        "margin_cents": margin_cents,
        "net_mean_num": net_mean_num,
        "net_mean_den": net_mean_den,
        "supported_count": supported_count,
        "unsupported_count": unsupported_count,
        "overclaim_count": overclaim_count,
    }
