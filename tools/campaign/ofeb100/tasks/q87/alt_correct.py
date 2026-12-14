import math

_REQUIRED = ("events", "baselines", "min_events", "min_sessions")


def _empty(code):
    return {"status": code, "event_count": 0, "session_count": 0, "raw_sum": 0,
            "control_sum": 0, "raw_mean_num": 0, "raw_mean_den": 0,
            "control_mean_num": 0, "control_mean_den": 0}


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def decide(packet):
    if not isinstance(packet, dict) or any(k not in packet for k in _REQUIRED):
        return _empty("invalid")
    min_events, min_sessions = packet["min_events"], packet["min_sessions"]
    if not (_integer(min_events) and min_events > 0):
        return _empty("invalid")
    if not (_integer(min_sessions) and min_sessions > 0):
        return _empty("invalid")

    ledger, baseline_rows = packet["events"], packet["baselines"]
    if not isinstance(ledger, list) or len(ledger) == 0 or not isinstance(baseline_rows, list):
        return _empty("invalid")

    identifiers = []
    observations = []
    for entry in ledger:
        if not (isinstance(entry, list) and len(entry) == 5):
            return _empty("invalid")
        event_id, session, direction, bucket, net = entry
        if not (_integer(event_id) and event_id >= 0):
            return _empty("invalid")
        if not (_integer(session) and session > 0):
            return _empty("invalid")
        if not (_integer(direction) and direction in (1, -1)):
            return _empty("invalid")
        if not (_integer(bucket) and bucket >= 0):
            return _empty("invalid")
        if not _integer(net):
            return _empty("invalid")
        identifiers.append(event_id)
        observations.append((session, direction, bucket, net))
    if len(set(identifiers)) != len(identifiers):
        return _empty("invalid")

    lookup = {}
    for entry in baseline_rows:
        if not (isinstance(entry, list) and len(entry) == 4):
            return _empty("invalid")
        session, direction, bucket, value = entry
        if not (_integer(session) and session > 0):
            return _empty("invalid")
        if not (_integer(direction) and direction in (1, -1)):
            return _empty("invalid")
        if not (_integer(bucket) and bucket >= 0):
            return _empty("invalid")
        if not _integer(value):
            return _empty("invalid")
        index = (session, direction, bucket)
        if index in lookup:
            return _empty("invalid")
        lookup[index] = value

    raw_sum = 0
    control_sum = 0
    days = set()
    for session, direction, bucket, net in observations:
        index = (session, direction, bucket)
        if index not in lookup:
            return _empty("missing_baseline")
        raw_sum += net
        control_sum += net - lookup[index]
        days.add(session)
    n = len(observations)
    if n < min_events or len(days) < min_sessions:
        return _empty("thin")

    raw_gcd = math.gcd(abs(raw_sum), n)
    control_gcd = math.gcd(abs(control_sum), n)
    if control_sum == 0:
        verdict = "vanishes"
    elif control_sum > 0:
        verdict = "persists"
    else:
        verdict = "reversed"
    return {"status": verdict, "event_count": n, "session_count": len(days),
            "raw_sum": raw_sum, "control_sum": control_sum,
            "raw_mean_num": raw_sum // raw_gcd, "raw_mean_den": n // raw_gcd,
            "control_mean_num": control_sum // control_gcd,
            "control_mean_den": n // control_gcd}
