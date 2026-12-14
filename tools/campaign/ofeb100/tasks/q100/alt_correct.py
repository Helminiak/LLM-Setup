PACKET_KEYS = {
    "authority",
    "authoritative_position",
    "orders_in_flight",
    "observations",
    "min_selected",
    "min_exercised",
    "trigger_magnitude",
    "decision_cents",
    "current_signal",
}


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _stop(status, reason):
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


def _well_formed(packet):
    if not isinstance(packet, dict):
        return False
    if len(packet) != len(PACKET_KEYS) or not PACKET_KEYS.issubset(packet):
        return False
    if packet["authority"] not in ("known", "unknown"):
        return False
    if isinstance(packet["authority"], bool):
        return False
    for name, low in (("min_selected", 1), ("min_exercised", 1),
                      ("orders_in_flight", 0), ("trigger_magnitude", 0),
                      ("decision_cents", 0)):
        value = packet[name]
        if not _integer(value) or value < low:
            return False
    if not _integer(packet["authoritative_position"]):
        return False
    if not _integer(packet["current_signal"]):
        return False
    rows = packet["observations"]
    if not isinstance(rows, list) or len(rows) == 0:
        return False
    ids = set()
    for row in rows:
        if not isinstance(row, list) or len(row) != 5:
            return False
        item_id, signal, outcome, selected, conditioned = row
        if not _integer(item_id) or item_id < 0 or item_id in ids:
            return False
        ids.add(item_id)
        if not _integer(signal) or not _integer(outcome):
            return False
        if not _integer(selected) or selected not in (0, 1):
            return False
        if not _integer(conditioned) or conditioned not in (0, 1):
            return False
    return True


def decide(packet):
    if not _well_formed(packet):
        return _stop("invalid", "invalid_input")
    rows = packet["observations"]
    selected_rows = [row for row in rows if row[3] == 1]
    exercised_rows = [
        row for row in selected_rows
        if row[1] != 0 and abs(row[1]) >= packet["trigger_magnitude"]
    ]
    long_edge = sum(row[2] for row in exercised_rows if row[1] > 0)
    short_edge = sum(row[2] for row in exercised_rows if row[1] < 0)
    edge = long_edge - short_edge
    if packet["authority"] != "known" or packet["orders_in_flight"] != 0:
        return _stop("abstain", "authoritative_state_unknown")
    if any(row[4] == 1 for row in selected_rows):
        return _stop("abstain", "selection_contaminated")
    if len(selected_rows) < packet["min_selected"]:
        return _stop("abstain", "insufficient_selection")
    if len(exercised_rows) < packet["min_exercised"]:
        return _stop("abstain", "rule_unexercised")
    signal = packet["current_signal"]
    threshold = packet["decision_cents"]
    position = packet["authoritative_position"]
    recommended = position
    if signal == 0:
        status, reason = "no_trade", "signal_zero"
    elif signal > 0:
        if edge > threshold:
            status, reason, recommended = "trade_long", "edge_above_threshold", position + 1
        elif edge == threshold:
            status, reason = "no_trade", "threshold_equality"
        else:
            status, reason = "no_trade", "threshold_not_met"
    else:
        if edge < -threshold:
            status, reason, recommended = "trade_short", "edge_above_threshold", position - 1
        elif edge == -threshold:
            status, reason = "no_trade", "threshold_equality"
        else:
            status, reason = "no_trade", "threshold_not_met"
    return {
        "status": status,
        "reason": reason,
        "selected_count": len(selected_rows),
        "exercised_count": len(exercised_rows),
        "long_edge_cents": long_edge,
        "short_edge_cents": short_edge,
        "edge_cents": edge,
        "decision_cents": threshold,
        "recommended_position": recommended,
    }
