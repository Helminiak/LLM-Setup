# violates: position_limit_threshold, authority_not_preference
KEYS = ("as_of", "max_age", "max_seq_lag", "max_abs_position", "leg", "mark",
        "journal_max_seq", "report_ledger", "report_execution", "request")
SIDES = ("buy", "sell")
LEGS = ("outright", "calendar_spread")


def _is_int(value):
    return type(value) is int


def _zero(status, reason):
    return {
        "status": status,
        "reason": reason,
        "action": "refuse",
        "resolved_position": 0,
        "ledger_position": 0,
        "execution_position": 0,
        "discrepancy": 0,
        "tick_cents": 0,
        "exposure_cents": 0,
        "projected_position": 0,
    }


def _price_ok(px, leg):
    if leg == "outright":
        return px > 0
    return True


def _valid(packet):
    if not isinstance(packet, dict):
        return False
    if set(packet.keys()) != set(KEYS):
        return False
    if not _is_int(packet["as_of"]) or packet["as_of"] < 0:
        return False
    for name in ("max_age", "max_seq_lag", "max_abs_position", "journal_max_seq"):
        if not _is_int(packet[name]) or packet[name] < 0:
            return False
    leg = packet["leg"]
    if leg not in LEGS:
        return False
    mark = packet["mark"]
    if not isinstance(mark, list) or len(mark) != 2:
        return False
    mark_tick, mark_at = mark
    if not _is_int(mark_tick) or not _price_ok(mark_tick, leg):
        return False
    if not _is_int(mark_at) or mark_at < 0 or mark_at > packet["as_of"]:
        return False
    ledger = packet["report_ledger"]
    if not isinstance(ledger, list) or len(ledger) != 4:
        return False
    lseq, lconf, lpos, lat = ledger
    if not _is_int(lseq) or lseq < 0:
        return False
    if not _is_int(lconf) or lconf not in (0, 1):
        return False
    if not _is_int(lpos):
        return False
    if not _is_int(lat) or lat < 0 or lat > packet["as_of"]:
        return False
    execution = packet["report_execution"]
    if not isinstance(execution, list) or len(execution) != 2:
        return False
    epos, eat = execution
    if not _is_int(epos):
        return False
    if not _is_int(eat) or eat < 0 or eat > packet["as_of"]:
        return False
    request = packet["request"]
    if not isinstance(request, list) or len(request) != 2:
        return False
    side, qty = request
    if side not in SIDES or not _is_int(qty) or qty <= 0:
        return False
    return True


def decide(packet):
    if not _valid(packet):
        return _zero("invalid", "invalid")
    leg = packet["leg"]
    tick = 1250 if leg == "outright" else 250
    lseq, lconf, lpos, _lat = packet["report_ledger"]
    epos, _eat = packet["report_execution"]

    lag = packet["journal_max_seq"] - lseq
    if lconf == 0:
        return _zero("state_unknown", "ledger_unconfirmed")
    if lag < 0:
        return _zero("state_unknown", "ledger_ahead")
    if lag > packet["max_seq_lag"]:
        return _zero("state_unknown", "ledger_stale")

    mark_tick, mark_at = packet["mark"]
    if packet["as_of"] - mark_at > packet["max_age"]:
        return _zero("mark_stale", "mark_stale")

    resolved = lpos
    discrepancy = abs(epos - lpos)
    if discrepancy == 0:
        status, reason = "agreed", "ok"
    else:
        status, reason = "resolved", "authoritative_ledger"

    side, qty = packet["request"]
    projected = resolved + qty if side == "buy" else resolved - qty
    action = "allow"
    if abs(projected) > packet["max_abs_position"]:
        if discrepancy == 0:
            status, reason, action = "refused", "position_limit", "refuse"
        else:
            reason, action = "position_limit", "refuse"

    exposure = resolved * mark_tick * tick
    return {
        "status": status,
        "reason": reason,
        "action": action,
        "resolved_position": resolved,
        "ledger_position": lpos,
        "execution_position": epos,
        "discrepancy": discrepancy,
        "tick_cents": tick,
        "exposure_cents": exposure,
        "projected_position": projected,
    }
