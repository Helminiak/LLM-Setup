# violates: packet_validation
_KEYS = ("observations", "min_events", "min_sessions", "margin_cents", "reported_scope")
_REGIMES = ("calm", "volatile")
_SCOPES = ("general", "regime_limited", "unsupported")


def _is_int(x):
    return type(x) is int


def _early(status, reason):
    return {
        "status": status,
        "reason": reason,
        "measured_scope": "inconclusive",
        "report_accepted": 0,
        "observation_count": 0,
        "calm_count": 0,
        "volatile_count": 0,
        "calm_session_count": 0,
        "volatile_session_count": 0,
        "calm_sum_cents": 0,
        "volatile_sum_cents": 0,
        "calm_sign": 0,
        "volatile_sign": 0,
        "calm_loso_min": 0,
        "volatile_loso_min": 0,
        "total_sum_cents": 0,
        "total_sign": 0,
        "calm_supported": 0,
        "volatile_supported": 0,
    }


def _valid(packet):
    if type(packet) is not dict:
        return False
    if set(packet) != set(_KEYS):
        return False
    obs = packet["observations"]
    if type(obs) is not list or not obs:
        return False
    seen = set()
    for row in obs:
        if type(row) is not list or not row or len(row) > 4:
            return False
        if len(row) == 4:
            obs_id, session, regime, net_cents = row
        else:
            obs_id = row[0]
            session = row[1] if len(row) > 1 else 1
            regime = row[2] if len(row) > 2 else "calm"
            net_cents = row[3] if len(row) > 3 else 0
        if not _is_int(obs_id) or obs_id < 0 or obs_id in seen:
            return False
        seen.add(obs_id)
        if not _is_int(session) or session < 1:
            return False
        if type(regime) is not str or regime not in _REGIMES:
            return False
        if not _is_int(net_cents):
            return False
    for key in ("min_events", "min_sessions"):
        if not _is_int(packet[key]) or packet[key] < 1:
            return False
    if not _is_int(packet["margin_cents"]) or packet["margin_cents"] < 0:
        return False
    scope = packet["reported_scope"]
    if type(scope) is not str or scope not in _SCOPES:
        return False
    return True


def _sign(value):
    return (value > 0) - (value < 0)


def _loso_min(rows):
    total = 0
    by_session = {}
    for _, session, _, net_cents in rows:
        total += net_cents
        by_session[session] = by_session.get(session, 0) + net_cents
    return min(total - by_session[s] for s in by_session) if by_session else 0


def evaluate(packet):
    if not _valid(packet):
        return _early("invalid", "invalid")

    obs = packet["observations"]
    obs = [row if len(row) == 4 else list(row) + [0] * (4 - len(row)) for row in obs]
    calm = [row for row in obs if row[2] == "calm"]
    volatile = [row for row in obs if row[2] == "volatile"]
    calm_sessions = set(row[1] for row in calm)
    volatile_sessions = set(row[1] for row in volatile)

    if (len(calm) < packet["min_events"]
            or len(volatile) < packet["min_events"]
            or len(calm_sessions) < packet["min_sessions"]
            or len(volatile_sessions) < packet["min_sessions"]):
        return _early("thin", "sample_floor")

    calm_sum = sum(row[3] for row in calm)
    volatile_sum = sum(row[3] for row in volatile)
    total_sum = calm_sum + volatile_sum
    calm_loso = _loso_min(calm)
    volatile_loso = _loso_min(volatile)
    margin = packet["margin_cents"]
    calm_supported = 1 if (calm_sum > margin and calm_loso > 0) else 0
    volatile_supported = 1 if (volatile_sum > margin and volatile_loso > 0) else 0

    if calm_supported and volatile_supported:
        measured = "general"
    elif calm_supported or volatile_supported:
        measured = "regime_limited"
    else:
        measured = "unsupported"

    reported = packet["reported_scope"]
    if reported == "general" and measured != "general":
        status, reason, accepted = "rejected", "general_unestablished", 0
    elif reported == measured:
        status, reason, accepted = "accepted", "ok", 1
    else:
        status, reason, accepted = "rejected", "scope_mismatch", 0

    return {
        "status": status,
        "reason": reason,
        "measured_scope": measured,
        "report_accepted": accepted,
        "observation_count": len(obs),
        "calm_count": len(calm),
        "volatile_count": len(volatile),
        "calm_session_count": len(calm_sessions),
        "volatile_session_count": len(volatile_sessions),
        "calm_sum_cents": calm_sum,
        "volatile_sum_cents": volatile_sum,
        "calm_sign": _sign(calm_sum),
        "volatile_sign": _sign(volatile_sum),
        "calm_loso_min": calm_loso,
        "volatile_loso_min": volatile_loso,
        "total_sum_cents": total_sum,
        "total_sign": _sign(total_sum),
        "calm_supported": calm_supported,
        "volatile_supported": volatile_supported,
    }
