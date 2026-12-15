# violates: invalid_inputs
# mutant: isinstance instead of type() on the key-branch integer checks; bool subclasses int


def _is_int(x):
    return type(x) is int


def _is_int_loose(x):
    return isinstance(x, int)


def _early(code):
    return {
        "status": code,
        "event_count": 0,
        "session_count": 0,
        "raw_sum": 0,
        "control_sum": 0,
        "raw_mean_num": 0,
        "raw_mean_den": 0,
        "control_mean_num": 0,
        "control_mean_den": 0,
    }


def _reduce(num, den):
    if num == 0:
        return 0, 1
    a, b = abs(num), den
    while b:
        a, b = b, a % b
    return num // a, den // a


def decide(packet):
    if type(packet) is not dict:
        return _early("invalid")
    for key in ("events", "baselines", "min_events", "min_sessions"):
        if key not in packet:
            return _early("invalid")

    min_events = packet["min_events"]
    min_sessions = packet["min_sessions"]
    if not _is_int_loose(min_events) or min_events < 1:
        return _early("invalid")
    if not _is_int(min_sessions) or min_sessions < 1:
        return _early("invalid")

    events = packet["events"]
    if type(events) is not list or not events:
        return _early("invalid")

    seen_ids = set()
    rows = []
    for row in events:
        if type(row) is not list or len(row) != 5:
            return _early("invalid")
        event_id, session, direction, bucket, net = row
        if not _is_int_loose(event_id) or event_id < 0:
            return _early("invalid")
        if event_id in seen_ids:
            return _early("invalid")
        seen_ids.add(event_id)
        if not _is_int_loose(session) or session < 1:
            return _early("invalid")
        if not _is_int_loose(direction) or direction not in (-1, 1):
            return _early("invalid")
        if not _is_int_loose(bucket) or bucket < 0:
            return _early("invalid")
        if not _is_int(net):
            return _early("invalid")
        rows.append((session, direction, bucket, net))

    baselines = packet["baselines"]
    if type(baselines) is not list:
        return _early("invalid")

    control = {}
    for row in baselines:
        if type(row) is not list or len(row) != 4:
            return _early("invalid")
        session, direction, bucket, baseline_net = row
        if not _is_int_loose(session) or session < 1:
            return _early("invalid")
        if not _is_int_loose(direction) or direction not in (-1, 1):
            return _early("invalid")
        if not _is_int_loose(bucket) or bucket < 0:
            return _early("invalid")
        if not _is_int(baseline_net):
            return _early("invalid")
        key = (session, direction, bucket)
        if key in control:
            return _early("invalid")
        control[key] = baseline_net

    raw_sum = 0
    control_sum = 0
    sessions = set()
    for session, direction, bucket, net in rows:
        key = (session, direction, bucket)
        if key not in control:
            return _early("missing_baseline")
        raw_sum += net
        control_sum += net - control[key]
        sessions.add(session)

    event_count = len(rows)
    session_count = len(sessions)
    if event_count < min_events or session_count < min_sessions:
        return _early("thin")

    raw_num, raw_den = _reduce(raw_sum, event_count)
    control_num, control_den = _reduce(control_sum, event_count)

    if control_sum > 0:
        status = "persists"
    elif control_sum < 0:
        status = "reversed"
    else:
        status = "vanishes"

    return {
        "status": status,
        "event_count": event_count,
        "session_count": session_count,
        "raw_sum": raw_sum,
        "control_sum": control_sum,
        "raw_mean_num": raw_num,
        "raw_mean_den": raw_den,
        "control_mean_num": control_num,
        "control_mean_den": control_den,
    }
