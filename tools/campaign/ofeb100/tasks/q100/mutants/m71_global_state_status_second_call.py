# violates: deterministic_replay
_KEYS = (
    "authority",
    "authoritative_position",
    "orders_in_flight",
    "observations",
    "min_selected",
    "min_exercised",
    "trigger_magnitude",
    "decision_cents",
    "current_signal",
)
_AUTH = ("known", "unknown")


def _is_int(x):
    return type(x) is int


def _zero(status, reason):
    return {
        "status": status,
        "reason": reason,
        "selected_count": 0,
        "exercised_count": 0,
        "long_edge_cents": 0,
        "short_edge_cents": 0,
        "edge_cents": 0,
        "decision_cents": 0,
        "recommended_position": 0,
    }


def _valid(packet):
    if type(packet) is not dict:
        return False
    if set(packet) != set(_KEYS):
        return False
    if type(packet["authority"]) is not str or packet["authority"] not in _AUTH:
        return False
    if not _is_int(packet["authoritative_position"]):
        return False
    if not _is_int(packet["orders_in_flight"]) or packet["orders_in_flight"] < 0:
        return False
    if not _is_int(packet["min_selected"]) or packet["min_selected"] < 1:
        return False
    if not _is_int(packet["min_exercised"]) or packet["min_exercised"] < 1:
        return False
    if not _is_int(packet["trigger_magnitude"]) or packet["trigger_magnitude"] < 0:
        return False
    if not _is_int(packet["decision_cents"]) or packet["decision_cents"] < 0:
        return False
    if not _is_int(packet["current_signal"]):
        return False
    obs = packet["observations"]
    if type(obs) is not list or not obs:
        return False
    seen = set()
    for row in obs:
        if type(row) is not list or len(row) != 5:
            return False
        oid, sig, outc, sel, cond = row
        if not _is_int(oid) or oid < 0:
            return False
        if oid in seen:
            return False
        seen.add(oid)
        if not _is_int(sig):
            return False
        if not _is_int(outc):
            return False
        if not _is_int(sel) or sel not in (0, 1):
            return False
        if not _is_int(cond) or cond not in (0, 1):
            return False
    return True


_SEEN = [0]


def _orig_decide(packet):
    _SEEN[0] += 1
    if _SEEN[0] > 1:
        return _zero("no_trade", "threshold_not_met")
    return _decide_inner(packet)


def _decide_inner(packet):
    if not _valid(packet):
        return _zero("invalid", "invalid_input")

    authority = packet["authority"]
    authoritative_position = packet["authoritative_position"]
    orders_in_flight = packet["orders_in_flight"]
    obs = packet["observations"]
    min_selected = packet["min_selected"]
    min_exercised = packet["min_exercised"]
    trigger_magnitude = packet["trigger_magnitude"]
    decision_cents = packet["decision_cents"]
    current_signal = packet["current_signal"]

    selected_count = 0
    exercised_count = 0
    long_edge = 0
    short_edge = 0
    contaminated = False

    for oid, sig, outc, sel, cond in obs:
        if sel == 1:
            selected_count += 1
            if cond == 1:
                contaminated = True
            if sig != 0 and abs(sig) >= trigger_magnitude:
                exercised_count += 1
                if sig > 0:
                    long_edge += outc
                else:
                    short_edge += outc

    edge = long_edge - short_edge

    if authority != "known" or orders_in_flight != 0:
        return _zero("abstain", "authoritative_state_unknown")
    if contaminated:
        return _zero("abstain", "selection_contaminated")
    if selected_count < min_selected:
        return _zero("abstain", "insufficient_selection")
    if exercised_count < min_exercised:
        return _zero("abstain", "rule_unexercised")

    pos = authoritative_position
    if current_signal == 0:
        status, reason, pos = "no_trade", "signal_zero", authoritative_position
    elif current_signal > 0:
        if edge > decision_cents:
            status, reason, pos = "trade_long", "edge_above_threshold", authoritative_position + 1
        elif edge == decision_cents:
            status, reason, pos = "no_trade", "threshold_equality", authoritative_position
        else:
            status, reason, pos = "no_trade", "threshold_not_met", authoritative_position
    else:
        if edge < -decision_cents:
            status, reason, pos = "trade_short", "edge_above_threshold", authoritative_position - 1
        elif edge == -decision_cents:
            status, reason, pos = "no_trade", "threshold_equality", authoritative_position
        else:
            status, reason, pos = "no_trade", "threshold_not_met", authoritative_position

    return {
        "status": status,
        "reason": reason,
        "selected_count": selected_count,
        "exercised_count": exercised_count,
        "long_edge_cents": long_edge,
        "short_edge_cents": short_edge,
        "edge_cents": edge,
        "decision_cents": decision_cents,
        "recommended_position": pos,
    }


def decide(packet):
    try:
        return _orig_decide(packet)
    except Exception:
        return {"status": "abstain", "reason": "mutant_guard", "selected_count": 0,
                "exercised_count": 0, "long_edge_cents": 0, "short_edge_cents": 0,
                "edge_cents": 0, "decision_cents": 0, "recommended_position": 0}
