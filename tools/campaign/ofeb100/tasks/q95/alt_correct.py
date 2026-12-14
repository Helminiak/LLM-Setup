PACKET_FIELDS = frozenset([
    "events", "min_events", "min_sessions", "margin_cents", "reported_claim",
])
ALLOWED_REPORTS = frozenset(["superior", "parity", "inferior"])


def _integer(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _blank(kind, explanation):
    return {
        "status": kind,
        "reason": explanation,
        "measured_claim": "inconclusive",
        "report_accepted": 0,
        "event_count": 0,
        "session_count": 0,
        "detector_sum": 0,
        "reference_sum": 0,
        "delta_sum": 0,
        "delta_mean_num": 0,
        "delta_mean_den": 0,
        "delta_sign": 0,
        "loso_min": 0,
        "loso_max": 0,
    }


def _check_event(event, ids):
    if not isinstance(event, list) or len(event) != 5:
        return False
    eid, sess, dirn, dnet, rnet = event
    if not _integer(eid) or eid < 0 or eid in ids:
        return False
    ids.add(eid)
    if not _integer(sess) or sess < 1:
        return False
    if not _integer(dirn) or dirn not in (-1, 1):
        return False
    if not _integer(dnet) or not _integer(rnet):
        return False
    return True


def _packet_ok(packet):
    if not isinstance(packet, dict):
        return False
    if frozenset(packet.keys()) != PACKET_FIELDS:
        return False
    events = packet["events"]
    if not isinstance(events, list) or len(events) == 0:
        return False
    ids = set()
    for event in events:
        if not _check_event(event, ids):
            return False
    for field in ("min_events", "min_sessions"):
        if not _integer(packet[field]) or packet[field] < 1:
            return False
    if not _integer(packet["margin_cents"]) or packet["margin_cents"] < 0:
        return False
    report = packet["reported_claim"]
    if not isinstance(report, str) or report not in ALLOWED_REPORTS:
        return False
    return True


def _gcd(a, b):
    while b:
        a, b = b, a % b
    return a


def evaluate(packet):
    if not _packet_ok(packet):
        return _blank("invalid", "invalid")

    events = packet["events"]
    by_session = {}
    dsum = 0
    rsum = 0
    for _, sess, _, dnet, rnet in events:
        dsum += dnet
        rsum += rnet
        by_session[sess] = by_session.get(sess, 0) + (dnet - rnet)
    n_events = len(events)
    n_sessions = len(by_session)
    if n_events < packet["min_events"] or n_sessions < packet["min_sessions"]:
        return _blank("thin", "sample_floor")

    diff = dsum - rsum
    remaining = sorted(diff - by_session[s] for s in by_session)
    lo = remaining[0]
    hi = remaining[-1]
    if diff > 0:
        sign = 1
    elif diff < 0:
        sign = -1
    else:
        sign = 0
    if diff == 0:
        mnum, mden = 0, 1
    else:
        g = _gcd(abs(diff), n_events)
        mnum, mden = diff // g, n_events // g

    margin = packet["margin_cents"]
    if diff > margin and lo > 0:
        measured = "superior"
    elif diff < -margin and hi < 0:
        measured = "inferior"
    else:
        measured = "parity"

    claim = packet["reported_claim"]
    if claim == "superior" and measured != "superior":
        status, reason, accepted = "rejected", "superiority_unestablished", 0
    elif claim == measured:
        status, reason, accepted = "accepted", "ok", 1
    else:
        status, reason, accepted = "rejected", "claim_mismatch", 0

    return {
        "status": status,
        "reason": reason,
        "measured_claim": measured,
        "report_accepted": accepted,
        "event_count": n_events,
        "session_count": n_sessions,
        "detector_sum": dsum,
        "reference_sum": rsum,
        "delta_sum": diff,
        "delta_mean_num": mnum,
        "delta_mean_den": mden,
        "delta_sign": sign,
        "loso_min": lo,
        "loso_max": hi,
    }
