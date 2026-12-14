from math import gcd

EVENT_KINDS = {"halt", "inhibit", "kill", "release"}
SIDES = {"buy", "sell"}
TICK_CENTS = {"outright": 1250, "calendar_spread": 250}


def _num(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _reject(status, reason):
    return {
        "status": status,
        "action": "refuse",
        "reason": reason,
        "position_before": 0,
        "position_after": 0,
        "average_entry_num": 0,
        "average_entry_den": 0,
        "realized_pnl_cents": 0,
        "unrealized_pnl_cents": 0,
        "fees_cents": 0,
        "net_pnl_cents": 0,
    }


def _price_valid(px, leg):
    return px > 0 if leg == "outright" else True


def _check(p):
    for key in ("as_of", "max_mark_age", "fee_per_contract_cents", "max_position"):
        if not _num(p.get(key)) or p[key] < 0:
            return False
    leg = p.get("leg")
    snap = p.get("snapshot")
    snap_seq = None
    if snap is not None:
        if type(snap) is not list or len(snap) != 3:
            return False
        snap_seq, flag, lots = snap
        if not _num(snap_seq) or snap_seq < 0 or not _num(flag) or flag not in (0, 1):
            return False
        if type(lots) is not list:
            return False
        side_seen = None
        for lot in lots:
            if type(lot) is not list or len(lot) != 3:
                return False
            side, qty, px = lot
            if side not in ("long", "short") or not _num(qty) or qty <= 0:
                return False
            if not _num(px) or not _price_valid(px, leg):
                return False
            if side_seen is not None and side_seen != side:
                return False
            side_seen = side
    fills = p.get("fills")
    if type(fills) is not list:
        return False
    seqs = set()
    for item in fills:
        if type(item) is not list or len(item) != 5:
            return False
        seq, side, qty, px, seen_at = item
        if not _num(seq) or seq <= 0 or side not in SIDES:
            return False
        if not _num(qty) or qty <= 0 or not _num(px) or not _price_valid(px, leg):
            return False
        if not _num(seen_at) or seen_at < 0 or seen_at > p["as_of"]:
            return False
        if seq in seqs or (snap_seq is not None and seq <= snap_seq):
            return False
        seqs.add(seq)
    unresolved = p.get("unresolved_reports")
    if type(unresolved) is not list:
        return False
    for u in unresolved:
        if not _num(u) or u < 0:
            return False
    events = p.get("emergency")
    if type(events) is not list:
        return False
    ev_seqs = set()
    for ev in events:
        if type(ev) is not list or len(ev) != 2:
            return False
        eseq, kind = ev
        if not _num(eseq) or eseq < 0 or kind not in EVENT_KINDS or eseq in ev_seqs:
            return False
        ev_seqs.add(eseq)
    mark = p.get("mark")
    if type(mark) is not list or len(mark) != 2:
        return False
    mark_px, mark_at = mark
    if not _num(mark_px) or not _price_valid(mark_px, leg):
        return False
    if not _num(mark_at) or mark_at < 0 or mark_at > p["as_of"]:
        return False
    req = p.get("request")
    if type(req) is not list or len(req) != 4:
        return False
    rside, rqty, rpx, rreduce = req
    if rside not in SIDES or not _num(rqty) or rqty <= 0:
        return False
    if not _num(rpx) or not _price_valid(rpx, leg):
        return False
    if not _num(rreduce) or rreduce not in (0, 1):
        return False
    return True


def _fill_open(lots, side, qty, px, rate):
    """lots: [[signed_qty, price], ...]; returns realised cents."""
    delta = 1 if side == "buy" else -1
    left = qty
    pnl = 0
    while left > 0 and lots and (lots[0][0] > 0) != (delta > 0):
        signed_qty, open_px = lots[0]
        close = left if left < abs(signed_qty) else abs(signed_qty)
        sign = 1 if signed_qty > 0 else -1
        pnl += (px - open_px) * close * rate * sign
        left -= close
        if close == abs(signed_qty):
            lots.pop(0)
        else:
            lots[0][0] += delta * close
    if left > 0:
        lots.append([delta * left, px])
    return pnl


def _result(lots, mark_px, realized, fee_qty, fee, rate, before):
    position = sum(q for q, _ in lots)
    den = sum(abs(q) for q, _ in lots)
    num = sum(abs(q) * px for q, px in lots)
    if den == 0:
        anum, aden = 0, 1
    else:
        d = gcd(abs(num), den)
        anum, aden = num // d, den // d
    unreal = sum((mark_px - px) * abs(q) * rate * (1 if q > 0 else -1)
                 for q, px in lots)
    fees = fee * fee_qty
    return position, anum, aden, realized, unreal, fees, realized + unreal - fees, before


def decide(packet):
    if not _check(packet):
        return _reject("invalid", "invalid")
    leg = packet["leg"]
    if leg not in TICK_CENTS:
        return _reject("unknown_leg", "unknown_leg")

    rate = TICK_CENTS[leg]
    if packet["emergency"]:
        last = sorted(packet["emergency"], key=lambda x: x[0])[-1]
        if last[1] != "release":
            return _reject("inhibited", "inhibited")

    snap = packet["snapshot"]
    if snap is None:
        return _reject("state_unknown", "missing_snapshot")
    snap_seq, complete, raw = snap
    if complete == 0:
        return _reject("state_unknown", "incomplete_snapshot")
    if packet["unresolved_reports"]:
        return _reject("state_unknown", "unresolved_report")
    ordered_fills = sorted(packet["fills"], key=lambda r: r[0])
    if [r[0] for r in ordered_fills] != list(range(snap_seq + 1, snap_seq + 1 + len(ordered_fills))):
        return _reject("state_unknown", "sequence_gap")

    mark_px, mark_at = packet["mark"]
    if packet["as_of"] - mark_at > packet["max_mark_age"]:
        return _reject("mark_stale", "mark_stale")

    lots = []
    for side, qty, px in raw:
        lots.append([qty if side == "long" else -qty, px])
    realized = 0
    fee_qty = 0
    for _, side, qty, px, _seen in ordered_fills:
        realized += _fill_open(lots, side, qty, px, rate)
        fee_qty += qty
    before = sum(q for q, _ in lots)

    rside, rqty, rpx, rreduce = packet["request"]
    blocked = None
    if rreduce:
        if before == 0:
            blocked = "reduce_only_no_position"
        elif (rside == "buy" and before > 0) or (rside == "sell" and before < 0):
            blocked = "reduce_only_same_side"
        elif rqty > abs(before):
            blocked = "reduce_only_exceeds_position"
    else:
        after = before + (rqty if rside == "buy" else -rqty)
        if abs(after) > packet["max_position"]:
            blocked = "position_limit"

    if blocked is None:
        realized += _fill_open(lots, rside, rqty, rpx, rate)
        fee_qty += rqty

    pos, anum, aden, real, unreal, fees, net, before = _result(
        lots, mark_px, realized, fee_qty, packet["fee_per_contract_cents"], rate, before)
    return {
        "status": "refused" if blocked else "allowed",
        "action": "refuse" if blocked else "allow",
        "reason": blocked or "ok",
        "position_before": before,
        "position_after": pos,
        "average_entry_num": anum,
        "average_entry_den": aden,
        "realized_pnl_cents": real,
        "unrealized_pnl_cents": unreal,
        "fees_cents": fees,
        "net_pnl_cents": net,
    }
