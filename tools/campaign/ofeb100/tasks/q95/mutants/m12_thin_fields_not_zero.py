# violates: sample_floors_thin, invalid_early_fields
import math

_PACKET_KEYS = ("events", "min_events", "min_sessions", "margin_cents", "reported_claim")
_CLAIMS = ("superior", "parity", "inferior")


def _is_int(x):
    return type(x) is int


def _early(status, reason):
    return {
        "status": status,
        "reason": reason,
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


def _valid_packet(packet):
    if type(packet) is not dict:
        return False
    if set(packet) != set(_PACKET_KEYS):
        return False
    events = packet["events"]
    if type(events) is not list or not events:
        return False
    seen_ids = set()
    for event in events:
        if type(event) is not list or len(event) != 5:
            return False
        event_id, session, direction, detector_net, reference_net = event
        if not _is_int(event_id) or event_id < 0:
            return False
        if event_id in seen_ids:
            return False
        seen_ids.add(event_id)
        if not _is_int(session) or session <= 0:
            return False
        if not _is_int(direction) or direction not in (-1, 1):
            return False
        if not _is_int(detector_net) or not _is_int(reference_net):
            return False
    for name in ("min_events", "min_sessions"):
        if not _is_int(packet[name]) or packet[name] < 1:
            return False
    if not _is_int(packet["margin_cents"]) or packet["margin_cents"] < 0:
        return False
    claim = packet["reported_claim"]
    if type(claim) is not str or claim not in _CLAIMS:
        return False
    return True


def evaluate(packet):
    if not _valid_packet(packet):
        return _early("invalid", "invalid")

    events = packet["events"]
    event_count = len(events)
    sessions = set()
    detector_sum = 0
    reference_sum = 0
    delta_by_session = {}
    for event in events:
        _, session, _, detector_net, reference_net = event
        sessions.add(session)
        detector_sum += detector_net
        reference_sum += reference_net
        delta = detector_net - reference_net
        delta_by_session[session] = delta_by_session.get(session, 0) + delta
    session_count = len(sessions)

    if event_count < packet["min_events"] or session_count < packet["min_sessions"]:
        _t = _early("thin", "sample_floor")
        _t["event_count"] = event_count
        _t["session_count"] = session_count
        _t["delta_sum"] = detector_sum - reference_sum
        return _t

    delta_sum = detector_sum - reference_sum
    leave_out = [delta_sum - delta_by_session[s] for s in sessions]
    loso_min = min(leave_out)
    loso_max = max(leave_out)
    delta_sign = (delta_sum > 0) - (delta_sum < 0)
    if delta_sum == 0:
        mean_num, mean_den = 0, 1
    else:
        divisor = math.gcd(abs(delta_sum), event_count)
        mean_num = delta_sum // divisor
        mean_den = event_count // divisor

    margin = packet["margin_cents"]
    if delta_sum > margin and loso_min > 0:
        measured = "superior"
    elif delta_sum < -margin and loso_max < 0:
        measured = "inferior"
    else:
        measured = "parity"

    reported = packet["reported_claim"]
    if reported == "superior" and measured != "superior":
        status, reason, accepted = "rejected", "superiority_unestablished", 0
    elif reported == measured:
        status, reason, accepted = "accepted", "ok", 1
    else:
        status, reason, accepted = "rejected", "claim_mismatch", 0

    return {
        "status": status,
        "reason": reason,
        "measured_claim": measured,
        "report_accepted": accepted,
        "event_count": event_count,
        "session_count": session_count,
        "detector_sum": detector_sum,
        "reference_sum": reference_sum,
        "delta_sum": delta_sum,
        "delta_mean_num": mean_num,
        "delta_mean_den": mean_den,
        "delta_sign": delta_sign,
        "loso_min": loso_min,
        "loso_max": loso_max,
    }
