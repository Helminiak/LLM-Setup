FIELDS = frozenset([
    "observations", "min_events", "min_sessions", "margin_cents", "reported_scope",
])
REGIME_NAMES = ("calm", "volatile")
SCOPE_NAMES = ("general", "regime_limited", "unsupported")


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _blank(status, reason):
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


def _row_ok(row, ids):
    if not isinstance(row, list) or len(row) != 4:
        return False
    oid, sess, regime, net = row
    if not _integer(oid) or oid < 0 or oid in ids:
        return False
    ids.add(oid)
    if not _integer(sess) or sess < 1:
        return False
    if not isinstance(regime, str) or regime not in REGIME_NAMES:
        return False
    if not _integer(net):
        return False
    return True


def _packet_ok(packet):
    if not isinstance(packet, dict):
        return False
    if frozenset(packet.keys()) != FIELDS:
        return False
    rows = packet["observations"]
    if not isinstance(rows, list) or len(rows) == 0:
        return False
    ids = set()
    for row in rows:
        if not _row_ok(row, ids):
            return False
    for field in ("min_events", "min_sessions"):
        if not _integer(packet[field]) or packet[field] < 1:
            return False
    if not _integer(packet["margin_cents"]) or packet["margin_cents"] < 0:
        return False
    scope = packet["reported_scope"]
    if not isinstance(scope, str) or scope not in SCOPE_NAMES:
        return False
    return True


def _sgn(number):
    if number > 0:
        return 1
    if number < 0:
        return -1
    return 0


def _regime_stats(rows):
    sums = {}
    for _, sess, _, net in rows:
        sums[sess] = sums.get(sess, 0) + net
    total = sum(sums.values())
    if not sums:
        return 0, 0, 0
    left = sorted(total - sums[s] for s in sums)
    return len(sums), total, left[0]


def evaluate(packet):
    if not _packet_ok(packet):
        return _blank("invalid", "invalid")

    rows = packet["observations"]
    grouped = {"calm": [], "volatile": []}
    for row in rows:
        grouped[row[2]].append(row)

    if any(len(grouped[name]) < packet["min_events"] for name in REGIME_NAMES):
        return _blank("thin", "sample_floor")
    if any(len(set(row[1] for row in grouped[name])) < packet["min_sessions"]
           for name in REGIME_NAMES):
        return _blank("thin", "sample_floor")

    calm_sessions, calm_sum, calm_loso = _regime_stats(grouped["calm"])
    vol_sessions, vol_sum, vol_loso = _regime_stats(grouped["volatile"])
    total_sum = calm_sum + vol_sum
    margin = packet["margin_cents"]

    supports = {}
    for name, total, loso in (("calm", calm_sum, calm_loso),
                              ("volatile", vol_sum, vol_loso)):
        supports[name] = 1 if (total > margin and loso > 0) else 0
    happy = supports["calm"] + supports["volatile"]
    if happy == 2:
        measured = "general"
    elif happy == 1:
        measured = "regime_limited"
    else:
        measured = "unsupported"

    claim = packet["reported_scope"]
    if claim == "general" and measured != "general":
        status, reason, accepted = "rejected", "general_unestablished", 0
    elif claim == measured:
        status, reason, accepted = "accepted", "ok", 1
    else:
        status, reason, accepted = "rejected", "scope_mismatch", 0

    return {
        "status": status,
        "reason": reason,
        "measured_scope": measured,
        "report_accepted": accepted,
        "observation_count": len(rows),
        "calm_count": len(grouped["calm"]),
        "volatile_count": len(grouped["volatile"]),
        "calm_session_count": calm_sessions,
        "volatile_session_count": vol_sessions,
        "calm_sum_cents": calm_sum,
        "volatile_sum_cents": vol_sum,
        "calm_sign": _sgn(calm_sum),
        "volatile_sign": _sgn(vol_sum),
        "calm_loso_min": calm_loso,
        "volatile_loso_min": vol_loso,
        "total_sum_cents": total_sum,
        "total_sign": _sgn(total_sum),
        "calm_supported": supports["calm"],
        "volatile_supported": supports["volatile"],
    }
