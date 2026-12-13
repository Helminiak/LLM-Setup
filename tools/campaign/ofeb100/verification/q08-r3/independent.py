from itertools import groupby
from json import dumps


def _deduplicate(events):
    by_sequence = sorted(events, key=lambda event: event["seq"])
    unique = []
    duplicate_count = 0
    conflict = False
    for _, group in groupby(by_sequence, key=lambda event: event["seq"]):
        first = next(group)
        unique.append(first)
        variants = {dumps(first, sort_keys=True)}
        for event in group:
            payload = dumps(event, sort_keys=True)
            if payload in variants:
                duplicate_count += 1
            else:
                variants.add(payload)
        conflict |= len(variants) > 1
    return unique, duplicate_count, conflict


def _eligible_events(events, horizon):
    eligible = []
    malformed = False
    for event in events:
        if not isinstance(event, dict):
            malformed = True
            continue
        recv = event.get("recv_time_ns")
        decision = event.get("decision_time_ns")
        if (type(recv) is int and recv > horizon
                or type(decision) is int and decision > horizon):
            continue
        if (type(recv) is not int or type(decision) is not int
                or type(event.get("seq")) is not int
                or not isinstance(event.get("session_id"), str)):
            malformed = True
            continue
        eligible.append(event)
    return eligible, malformed


def _quote_prices(record):
    bid = record.get("bid_tick")
    ask = record.get("ask_tick")
    bid_qty = record.get("bid_qty")
    ask_qty = record.get("ask_qty")
    if any(type(value) is not int for value in (bid, ask, bid_qty, ask_qty)):
        return None
    if bid > ask or min(bid_qty, ask_qty) < 0:
        return None
    return bid, ask


def _direction(quote, price):
    if quote is not None:
        bid, ask = quote
        if bid < ask:
            if price == ask:
                return "buy"
            if price == bid:
                return "sell"
    return "unknown"


def solve(events, snapshots, decision_time_ns):
    eligible, malformed = _eligible_events(events, decision_time_ns)
    unique, duplicate_count, conflict = _deduplicate(eligible)
    sessions = {event["session_id"] for event in eligible}
    by_watermark = {}
    for snapshot in snapshots:
        if isinstance(snapshot, dict) and type(snapshot.get("snapshot_seq")) is int:
            by_watermark.setdefault(snapshot["snapshot_seq"], []).append(snapshot)

    status, label = "complete", "abstain"
    reason = None
    if conflict:
        reason = "conflicting_duplicate"
    elif malformed:
        reason = "invalid_transition"
    elif not unique:
        reason = "no_data"

    last_seq = None
    quote = None
    quantities = {"buy": 0, "sell": 0, "unknown": 0}
    trades = quantities.copy()
    if reason is None:
        for event in unique:
            seq = event["seq"]
            if last_seq is not None and seq != last_seq + 1:
                matching = by_watermark.get(seq - 1, ())
                if not matching:
                    reason = "unrecovered_gap"
                    break
                snapshot = matching[0]
                quote = _quote_prices(snapshot)
                snapshot_session = snapshot.get("session_id")
                if (quote is None or not isinstance(snapshot_session, str)
                        or any(_quote_prices(other) != quote
                               or other.get("session_id") != snapshot_session
                               or other.get("bid_qty") != snapshot["bid_qty"]
                               or other.get("ask_qty") != snapshot["ask_qty"]
                               for other in matching[1:])):
                    reason = "invalid_transition"
                    break
                sessions.add(snapshot_session)
                status = "recovered"

            kind = event.get("kind")
            if type(event.get("event_time_ns")) is not int:
                reason = "invalid_transition"
                break
            if kind == "quote":
                quote = _quote_prices(event)
                if quote is None:
                    reason = "invalid_transition"
                    break
            elif kind == "trade":
                price = event.get("price_tick")
                qty = event.get("qty")
                if type(price) is not int or type(qty) is not int or qty <= 0:
                    reason = "invalid_transition"
                    break
                direction = _direction(quote, price)
                quantities[direction] += qty
                trades[direction] += 1
            else:
                reason = "invalid_transition"
                break
            last_seq = seq

    total = sum(quantities.values())
    unknown = quantities["unknown"]
    imbalance = quantities["buy"] - quantities["sell"]
    if reason is not None:
        status = "abstain"
    elif total == 0:
        reason = "no_trades"
    elif unknown > 0:
        reason = "unknown_aggressor_direction"
    else:
        label, reason = "classified", "complete_classification"

    return {
        "status": status,
        "reason": reason,
        "duplicate_count": duplicate_count,
        "last_seq": last_seq,
        "sessions": sorted(sessions),
        "label": label,
        "buy_qty": quantities["buy"],
        "sell_qty": quantities["sell"],
        "unknown_qty": unknown,
        "total_qty": total,
        "buy_trades": trades["buy"],
        "sell_trades": trades["sell"],
        "unknown_trades": trades["unknown"],
        "signed_imbalance_qty": imbalance,
        "unknown_share_ppm": unknown * 1000000 // total if total else 0,
        "classification_bias_range_qty": [imbalance - unknown, imbalance + unknown],
    }
