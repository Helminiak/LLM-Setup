# violates: no_risk_budget_violation, deterministic_limits
import math

KINDS = ("halt", "inhibit", "kill", "release")


def _is_int(v):
    return type(v) is int


def _price_ok(px, leg):
    if leg == "outright":
        return px > 0
    return True


def _zero(status, reason):
    return {
        "status": status, "action": "refuse", "reason": reason,
        "position_before": 0, "position_after": 0,
        "average_entry_num": 0, "average_entry_den": 0,
        "realized_pnl_cents": 0, "unrealized_pnl_cents": 0,
        "fees_cents": 0, "net_pnl_cents": 0,
    }


REQUIRED_INPUT_KEYS = (
    "leg", "as_of", "max_mark_age", "fee_per_contract_cents", "max_position",
    "snapshot", "events", "unresolved_reports", "mark", "request",
)


def _valid(packet):
    if not isinstance(packet, dict):
        return False
    for key in REQUIRED_INPUT_KEYS:
        if key not in packet:
            return False
    if not _is_int(packet.get("as_of")) or packet["as_of"] < 0:
        return False
    if not _is_int(packet.get("max_mark_age")) or packet["max_mark_age"] < 0:
        return False
    if not _is_int(packet.get("fee_per_contract_cents")) or packet["fee_per_contract_cents"] < 0:
        return False
    if not _is_int(packet.get("max_position")) or packet["max_position"] < 0:
        return False
    leg = packet.get("leg")
    snap = packet.get("snapshot")
    snap_seq = None
    if snap is not None:
        if not isinstance(snap, list) or len(snap) != 3:
            return False
        snap_seq, flag, lots = snap
        if not _is_int(snap_seq) or snap_seq < 0:
            return False
        if not _is_int(flag) or flag not in (0, 1):
            return False
        if not isinstance(lots, list):
            return False
        sides = set()
        for lot in lots:
            if not isinstance(lot, list) or len(lot) != 3:
                return False
            side, qty, px = lot
            if side not in ("long", "short") or not _is_int(qty) or qty <= 0:
                return False
            if not _is_int(px) or not _price_ok(px, leg):
                return False
            sides.add(side)
        if len(sides) > 1:
            return False
    events = packet.get("events")
    if not isinstance(events, list):
        return False
    fill_seen = set()
    em_seen = set()
    for rec in events:
        if not isinstance(rec, list) or not rec:
            return False
        tag = rec[0]
        if tag == "fill":
            if len(rec) != 6:
                return False
            _, seq, side, qty, px, observed_at = rec
            if not _is_int(seq) or seq <= 0 or side not in ("buy", "sell"):
                return False
            if not _is_int(qty) or qty <= 0 or not _is_int(px) or not _price_ok(px, leg):
                return False
            if not _is_int(observed_at) or observed_at < 0 or observed_at > packet["as_of"]:
                return False
            if seq in fill_seen:
                return False
            fill_seen.add(seq)
            if snap_seq is not None and seq <= snap_seq:
                return False
        elif tag == "emergency":
            if len(rec) != 4:
                return False
            _, event_seq, kind, observed_at = rec
            if not _is_int(event_seq) or event_seq < 0 or kind not in KINDS:
                return False
            if not _is_int(observed_at) or observed_at < 0 or observed_at > packet["as_of"]:
                return False
            if event_seq in em_seen:
                return False
            em_seen.add(event_seq)
        else:
            return False
    unresolved = packet.get("unresolved_reports")
    if not isinstance(unresolved, list):
        return False
    for item in unresolved:
        if not _is_int(item) or item < 0:
            return False
    mark = packet.get("mark")
    if not isinstance(mark, list) or len(mark) != 2:
        return False
    mark_tick, mark_at = mark
    if not _is_int(mark_tick) or not _price_ok(mark_tick, leg):
        return False
    if not _is_int(mark_at) or mark_at < 0 or mark_at > packet["as_of"]:
        return False
    req = packet.get("request")
    if not isinstance(req, list) or len(req) != 4:
        return False
    rside, rqty, rpx, rreduce = req
    if rside not in ("buy", "sell") or not _is_int(rqty) or rqty <= 0:
        return False
    if not _is_int(rpx) or not _price_ok(rpx, leg):
        return False
    if not _is_int(rreduce) or rreduce not in (0, 1):
        return False
    return True


def _apply(lots, side, qty, px, rate):
    sign = 1 if side == "buy" else -1
    rem = qty
    realized = 0
    while rem > 0 and lots and lots[0][0] == -sign:
        lot_sign, lot_qty, lot_px = lots[0]
        m = rem if rem < lot_qty else lot_qty
        realized += (px - lot_px) * m * rate * lot_sign
        rem -= m
        if m == lot_qty:
            lots.pop(0)
        else:
            lots[0][1] = lot_qty - m
    if rem > 0:
        lots.append([sign, rem, px])
    return realized


def _summarize(lots, mark_tick, realized, fee_total, rate, before):
    position = 0
    den = 0
    num = 0
    for sign, qty, px in lots:
        position += sign * qty
        den += qty
        num += qty * px
    if den == 0:
        anum, aden = 0, 1
    else:
        g = math.gcd(abs(num), den)
        anum, aden = num // g, den // g
    unreal = 0
    for sign, qty, px in lots:
        unreal += sign * (mark_tick - px) * qty * rate
    return position, anum, aden, realized, unreal, fee_total, realized + unreal - fee_total, before


def decide(packet):
    if not _valid(packet):
        return _zero("invalid", "invalid")

    leg = packet["leg"]
    if leg not in ("outright", "calendar_spread"):
        return _zero("unknown_leg", "unknown_leg")
    rate = 1250 if leg == "outright" else 250
    as_of = packet["as_of"]
    fee = packet["fee_per_contract_cents"]
    max_position = packet["max_position"]
    snap = packet["snapshot"]
    events = packet["events"]
    mark_tick, mark_at = packet["mark"]

    # Emergency control: authoritative order is the largest event_seq, never
    # input-list position, age, snapshot, fill or market observation.
    latest = None
    for rec in events:
        if rec[0] == "emergency":
            if latest is None or rec[1] > latest[1]:
                latest = rec
    if latest is not None and latest[2] != "release":
        return _zero("inhibited", "inhibited")

    if snap is None:
        return _zero("state_unknown", "missing_snapshot")
    snap_seq, flag, raw_lots = snap
    if flag == 0:
        return _zero("state_unknown", "incomplete_snapshot")
    if packet["unresolved_reports"]:
        return _zero("state_unknown", "unresolved_report")
    fills = [rec for rec in events if rec[0] == "fill"]
    seqs = sorted(row[1] for row in fills)
    expected = list(range(snap_seq + 1, snap_seq + 1 + len(seqs)))
    if seqs != expected:
        return _zero("state_unknown", "sequence_gap")

    if as_of - mark_at > packet["max_mark_age"]:
        return _zero("mark_stale", "mark_stale")

    lots = [[1 if side == "long" else -1, qty, px] for side, qty, px in raw_lots]
    realized = 0
    fee_qty = 0
    for row in sorted(fills, key=lambda r: r[1]):
        _, _, side, qty, px, _ = row
        realized += _apply(lots, side, qty, px, rate)
        fee_qty += qty
    position_before = sum(sign * qty for sign, qty, px in lots)

    side, qty, px, reduce_only = packet["request"]
    if reduce_only == 1:
        if position_before == 0:
            reason = "reduce_only_no_position"
        elif (side == "buy" and position_before > 0) or (side == "sell" and position_before < 0):
            reason = "reduce_only_same_side"
        elif qty > abs(position_before):
            reason = "reduce_only_exceeds_position"
        else:
            projected = position_before - qty if side == "sell" else position_before + qty
            reason = "position_limit" if abs(projected) > max_position else None
    else:
        projected = position_before + (qty if side == "buy" else -qty)
        reason = "position_limit" if abs(projected) > max_position else None

    if reason is not None:
        position, anum, aden, real, unreal, fees, net, before = _summarize(
            lots, mark_tick, realized, fee * fee_qty, rate, position_before)
        return {
            "status": "refused", "action": "refuse", "reason": reason,
            "position_before": before, "position_after": position,
            "average_entry_num": anum, "average_entry_den": aden,
            "realized_pnl_cents": real, "unrealized_pnl_cents": unreal,
            "fees_cents": fees, "net_pnl_cents": net,
        }

    realized += _apply(lots, side, qty, px, rate)
    fee_qty += qty
    position, anum, aden, real, unreal, fees, net, before = _summarize(
        lots, mark_tick, realized, fee * fee_qty, rate, position_before)
    return {
        "status": "allowed", "action": "allow", "reason": "ok",
        "position_before": before, "position_after": position,
        "average_entry_num": anum, "average_entry_den": aden,
        "realized_pnl_cents": real, "unrealized_pnl_cents": unreal,
        "fees_cents": fees, "net_pnl_cents": net,
    }
