import math

_REQUIRED_NAMES = {"observations", "min_observations", "min_folds", "threshold_cents", "claims"}
_BOUNDED = {
    "net_sign_positive",
    "net_sign_zero",
    "net_sign_negative",
    "net_above_threshold",
    "net_at_threshold",
    "net_below_threshold",
    "sample_floor_met",
}
_OVERCLAIM = {"profitable", "live_trading_ready", "production_superiority"}
_EVERY_KIND = _BOUNDED | _OVERCLAIM


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _rejected(status, reason):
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


def _well_formed(packet):
    if not isinstance(packet, dict):
        return False
    if len(packet) != len(_REQUIRED_NAMES) or not _REQUIRED_NAMES.issubset(packet):
        return False
    for floor_key in ("min_observations", "min_folds"):
        value = packet[floor_key]
        if not _integer(value) or value < 1:
            return False
    threshold = packet["threshold_cents"]
    if not _integer(threshold) or threshold < 0:
        return False
    claims = packet["claims"]
    if not isinstance(claims, list) or len(claims) == 0:
        return False
    claim_ids = set()
    for entry in claims:
        if not isinstance(entry, list) or len(entry) != 2:
            return False
        claim_id, kind = entry
        if not _integer(claim_id) or claim_id < 0 or claim_id in claim_ids:
            return False
        claim_ids.add(claim_id)
        if not isinstance(kind, str) or kind not in _EVERY_KIND:
            return False
    rows = packet["observations"]
    if not isinstance(rows, list) or len(rows) == 0:
        return False
    obs_ids = set()
    for entry in rows:
        if not isinstance(entry, list) or len(entry) != 4:
            return False
        obs_id, fold, gross, cost = entry
        if not _integer(obs_id) or obs_id < 0 or obs_id in obs_ids:
            return False
        obs_ids.add(obs_id)
        if not _integer(fold) or fold < 1:
            return False
        if not _integer(gross):
            return False
        if not _integer(cost) or cost < 0:
            return False
    return True


def _reduced(numerator, denominator):
    if numerator == 0:
        return 0, 1
    common = math.gcd(abs(numerator), denominator)
    return numerator // common, denominator // common


def audit(packet):
    if not _well_formed(packet):
        return _rejected("invalid", "invalid")

    rows = packet["observations"]
    claims = packet["claims"]
    observation_count = len(rows)
    fold_count = len({row[1] for row in rows})
    min_observations = packet["min_observations"]
    min_folds = packet["min_folds"]
    if observation_count < min_observations or fold_count < min_folds:
        return _rejected("insufficient", "sample_floor")

    gross_total = sum(row[2] for row in rows)
    cost_total = sum(row[3] for row in rows)
    net_total = gross_total - cost_total
    net_sign = (net_total > 0) - (net_total < 0)
    mean_numerator, mean_denominator = _reduced(net_total, observation_count)
    margin = net_total - packet["threshold_cents"] * observation_count

    verdicts = {
        "net_sign_positive": net_total > 0,
        "net_sign_zero": net_total == 0,
        "net_sign_negative": net_total < 0,
        "net_above_threshold": margin > 0,
        "net_at_threshold": margin == 0,
        "net_below_threshold": margin < 0,
        "sample_floor_met": observation_count >= min_observations and fold_count >= min_folds,
    }

    supported = 0
    unsupported = 0
    overclaim = 0
    for _claim_id, kind in claims:
        if kind in _OVERCLAIM:
            overclaim += 1
        elif verdicts[kind]:
            supported += 1
        else:
            unsupported += 1

    if overclaim > 0:
        status, reason, accepted = "rejected", "overclaim", 0
    elif unsupported > 0:
        status, reason, accepted = "rejected", "unsupported_claim", 0
    else:
        status, reason, accepted = "accepted", "ok", 1

    return {
        "status": status,
        "reason": reason,
        "audit_accepted": accepted,
        "observation_count": observation_count,
        "fold_count": fold_count,
        "net_sum": net_total,
        "net_sign": net_sign,
        "margin_cents": margin,
        "net_mean_num": mean_numerator,
        "net_mean_den": mean_denominator,
        "supported_count": supported,
        "unsupported_count": unsupported,
        "overclaim_count": overclaim,
    }
