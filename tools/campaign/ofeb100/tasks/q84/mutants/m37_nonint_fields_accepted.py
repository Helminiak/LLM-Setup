# violates: no_entry_invalid_state, rule_1
import math

KINDS = ("halt", "inhibit", "kill", "release")


def _is_int(v):
    return type(v) is int


def _is_num(v):
    return type(v) in (int, float)


def _ints(v):
    if type(v) is float:
        return int(v)
    if type(v) is list:
        return [_ints(x) for x in v]
    if type(v) is dict:
        return {k: _ints(x) for k, x in v.items()}
    return v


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


def _valid(packet):
    if not _is_int(packet.get("as_of")) or packet["as_of"] < 0:
        return False
    if not _is_int(packet.get("max_mark_age")) or packet["max_mark_age"] < 0:
        return False
    if not _is_num(packet.get("fee_per_contract_cents")) or packet["fee_per_contract_cents"] < 0:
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
        if not _is_num(snap_seq) or snap_seq < 0:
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
            if side not in ("long", "short") or not _is_num(qty) or qty <= 0:
                return False
            if not _is_num(px) or not _price_ok(px, leg):
                return False
            sides.add(side)
        if len(sides) > 1:
            return False
    fills = packet.get("fills")
    if not isinstance(fills, list):
        return False
    seen = set()
    for row in fills:
        if not isinstance(row, list) or len(row) != 5:
            return False
        seq, side, qty, px, observed_at = row
        if not _is_int(seq) or seq <= 0 or side not in ("buy", "sell"):
            return False
        if not _is_num(qty) or qty <= 0 or not _is_num(px) or not _price_ok(px, leg):
            return False
        if not _is_int(observed_at) or observed_at < 0 or observed_at > packet["as_of"]:
            return False
        if seq in seen:
            return False
        seen.add(seq)
        if snap_seq is not None and seq <= snap_seq:
            return False
    unresolved = packet.get("unresolved_reports")
    if not isinstance(unresolved, list):
        return False
    for item in unresolved:
        if not _is_num(item) or item < 0:
            return False
    emergency = packet.get("emergency")
    if not isinstance(emergency, list):
        return False
    eseen = set()
    for ev in emergency:
        if not isinstance(ev, list) or len(ev) != 2:
            return False
        eseq, kind = ev
        if not _is_num(eseq) or eseq < 0 or kind not in KINDS or eseq in eseen:
            return False
        eseen.add(eseq)
    mark = packet.get("mark")
    if not isinstance(mark, list) or len(mark) != 2:
        return False
    mark_tick, mark_at = mark
    if not _is_num(mark_tick) or not _price_ok(mark_tick, leg):
        return False
    if not _is_int(mark_at) or mark_at < 0 or mark_at > packet["as_of"]:
        return False
    req = packet.get("request")
    if not isinstance(req, list) or len(req) != 4:
        return False
    rside, rqty, rpx, rreduce = req
    if rside not in ("buy", "sell") or not _is_num(rqty) or rqty <= 0:
        return False
    if not _is_num(rpx) or not _price_ok(rpx, leg):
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
        g = math.gcd(int(abs(num)), int(den))
        anum, aden = num // g, den // g
    unreal = 0
    for sign, qty, px in lots:
        unreal += sign * (mark_tick - px) * qty * rate
    return position, anum, aden, realized, unreal, fee_total, realized + unreal - fee_total, before


def decide(packet):
    if not _valid(packet):
        return _zero("invalid", "invalid")
    packet = _ints(packet)

    leg = packet["leg"]
    if leg not in ("outright", "calendar_spread"):
        return _zero("unknown_leg", "unknown_leg")
    rate = 1250 if leg == "outright" else 250
    as_of = packet["as_of"]
    fee = packet["fee_per_contract_cents"]
    max_position = packet["max_position"]
    snap = packet["snapshot"]
    fills = packet["fills"]
    emergency = packet["emergency"]

    active = False
    if emergency:
        latest = max(emergency, key=lambda ev: ev[0])
        active = latest[1] != "release"
    if active:
        return _zero("inhibited", "inhibited")

    if snap is None:
        return _zero("state_unknown", "missing_snapshot")
    snap_seq, flag, raw_lots = snap
    snap_seq = int(snap_seq)
    if flag == 0:
        return _zero("state_unknown", "incomplete_snapshot")
    if packet["unresolved_reports"]:
        return _zero("state_unknown", "unresolved_report")
    seqs = sorted(row[0] for row in fills)
    expected = list(range(snap_seq + 1, snap_seq + 1 + len(seqs)))
    if seqs != expected:
        return _zero("state_unknown", "sequence_gap")

    mark_tick, mark_at = packet["mark"]
    if as_of - mark_at > packet["max_mark_age"]:
        return _zero("mark_stale", "mark_stale")

    lots = [[1 if side == "long" else -1, qty, px] for side, qty, px in raw_lots]
    realized = 0
    fee_qty = 0
    for row in sorted(fills, key=lambda r: r[0]):
        _, side, qty, px, _ = row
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
            reason = None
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
