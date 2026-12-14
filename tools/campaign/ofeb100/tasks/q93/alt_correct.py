"""Independent alternative implementation of the Q93 position-disagreement contract."""
REQUIRED = frozenset({
    "as_of", "max_age", "max_seq_lag", "max_abs_position", "leg",
    "mark", "journal_max_seq", "report_ledger", "report_execution", "request",
})
TICK_BY_LEG = {"outright": 1250, "calendar_spread": 250}


def _n(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _refuse(status, reason):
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


def _shape_ok(pkt):
    if type(pkt) is not dict or frozenset(pkt.keys()) != REQUIRED:
        return False
    if not _n(pkt["as_of"]) or pkt["as_of"] < 0:
        return False
    for field in ("max_age", "max_seq_lag", "max_abs_position", "journal_max_seq"):
        if not _n(pkt[field]) or pkt[field] < 0:
            return False
    if pkt["leg"] not in TICK_BY_LEG:
        return False
    leg = pkt["leg"]

    mark = pkt["mark"]
    if type(mark) is not list or len(mark) != 2:
        return False
    if not _n(mark[0]) or not _n(mark[1]):
        return False
    if leg == "outright" and mark[0] <= 0:
        return False
    if not (0 <= mark[1] <= pkt["as_of"]):
        return False

    led = pkt["report_ledger"]
    if type(led) is not list or len(led) != 4:
        return False
    if not (_n(led[0]) and led[0] >= 0):
        return False
    if not (_n(led[1]) and led[1] in (0, 1)):
        return False
    if not _n(led[2]) or not _n(led[3]) or not (0 <= led[3] <= pkt["as_of"]):
        return False

    exe = pkt["report_execution"]
    if type(exe) is not list or len(exe) != 2:
        return False
    if not _n(exe[0]) or not _n(exe[1]) or not (0 <= exe[1] <= pkt["as_of"]):
        return False

    req = pkt["request"]
    if type(req) is not list or len(req) != 2:
        return False
    if req[0] not in ("buy", "sell") or not _n(req[1]) or req[1] <= 0:
        return False
    return True


def decide(packet):
    if not _shape_ok(packet):
        return _refuse("invalid", "invalid")

    leg = packet["leg"]
    tick = TICK_BY_LEG[leg]
    lseq, confirmed, lpos, _ = packet["report_ledger"]
    epos, _ = packet["report_execution"]

    if confirmed != 1:
        return _refuse("state_unknown", "ledger_unconfirmed")
    lag = packet["journal_max_seq"] - lseq
    if lag < 0:
        return _refuse("state_unknown", "ledger_ahead")
    if lag > packet["max_seq_lag"]:
        return _refuse("state_unknown", "ledger_stale")

    mark_tick, mark_at = packet["mark"]
    if packet["as_of"] - mark_at > packet["max_age"]:
        return _refuse("mark_stale", "mark_stale")

    gap = epos - lpos
    if gap < 0:
        gap = -gap
    if gap == 0:
        status = "agreed"
        reason = "ok"
    else:
        status = "resolved"
        reason = "authoritative_ledger"

    side, qty = packet["request"]
    if side == "buy":
        projected = lpos + qty
    else:
        projected = lpos - qty

    action = "allow"
    if abs(projected) > packet["max_abs_position"]:
        status = "refused"
        reason = "position_limit"
        action = "refuse"

    return {
        "status": status,
        "reason": reason,
        "action": action,
        "resolved_position": lpos,
        "ledger_position": lpos,
        "execution_position": epos,
        "discrepancy": gap,
        "tick_cents": tick,
        "exposure_cents": lpos * mark_tick * tick,
        "projected_position": projected,
    }
