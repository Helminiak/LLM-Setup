from math import gcd

TICK_CENTS = {"outright": 1250, "calendar_spread": 250}
CONTROL_KINDS = {"halt", "inhibit", "kill", "release"}


def _plain_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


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


def _positive_price(value, leg):
    if not _plain_int(value):
        return False
    return value > 0 if leg == "outright" else True


def _valid(packet):
    if not isinstance(packet, dict):
        return False
    for key in ("leg", "as_of", "max_mark_age", "fee_per_contract_cents",
                "max_position", "snapshot", "events", "unresolved_reports",
                "mark", "request"):
        if key not in packet:
            return False
    for key in ("as_of", "max_mark_age", "fee_per_contract_cents", "max_position"):
        value = packet.get(key)
        if not _plain_int(value) or value < 0:
            return False
    as_of = packet["as_of"]
    leg = packet.get("leg")
    snap = packet.get("snapshot")
    snap_seq = None
    if snap is not None:
        if type(snap) is not list or len(snap) != 3:
            return False
        snap_seq, complete, lots = snap
        if not _plain_int(snap_seq) or snap_seq < 0:
            return False
        if not _plain_int(complete) or complete not in (0, 1):
            return False
        if type(lots) is not list:
            return False
        seen_side = None
        for lot in lots:
            if type(lot) is not list or len(lot) != 3:
                return False
            side, qty, px = lot
            if side not in ("long", "short") or not _plain_int(qty) or qty <= 0:
                return False
            if not _positive_price(px, leg):
                return False
            if seen_side is not None and seen_side != side:
                return False
            seen_side = side
    events = packet.get("events")
    if type(events) is not list:
        return False
    fill_seqs = set()
    emergency_seqs = set()
    for rec in events:
        if type(rec) is not list or len(rec) == 0:
            return False
        if rec[0] == "fill":
            if len(rec) != 6:
                return False
            _, seq, side, qty, px, observed_at = rec
            if not _plain_int(seq) or seq <= 0:
                return False
            if side not in ("buy", "sell") or not _plain_int(qty) or qty <= 0:
                return False
            if not _positive_price(px, leg):
                return False
            if not _plain_int(observed_at) or observed_at < 0 or observed_at > as_of:
                return False
            if seq in fill_seqs or (snap_seq is not None and seq <= snap_seq):
                return False
            fill_seqs.add(seq)
        elif rec[0] == "emergency":
            if len(rec) != 4:
                return False
            _, event_seq, kind, observed_at = rec
            if not _plain_int(event_seq) or event_seq < 0 or kind not in CONTROL_KINDS:
                return False
            if not _plain_int(observed_at) or observed_at < 0 or observed_at > as_of:
                return False
            if event_seq in emergency_seqs:
                return False
            emergency_seqs.add(event_seq)
        else:
            return False
    unresolved = packet.get("unresolved_reports")
    if type(unresolved) is not list:
        return False
    for item in unresolved:
        if not _plain_int(item) or item < 0:
            return False
    mark = packet.get("mark")
    if type(mark) is not list or len(mark) != 2:
        return False
    mark_px, mark_at = mark
    if not _positive_price(mark_px, leg):
        return False
    if not _plain_int(mark_at) or mark_at < 0 or mark_at > as_of:
        return False
    request = packet.get("request")
    if type(request) is not list or len(request) != 4:
        return False
    rside, rqty, rpx, reduce_only = request
    if rside not in ("buy", "sell") or not _plain_int(rqty) or rqty <= 0:
        return False
    if not _positive_price(rpx, leg):
        return False
    if not _plain_int(reduce_only) or reduce_only not in (0, 1):
        return False
    return True


def _feed(lots, side, qty, px, rate):
    """lots hold [signed_qty, open_tick]; return realised cents."""
    delta = 1 if side == "buy" else -1
    remaining = qty
    realised = 0
    while remaining > 0 and lots and (lots[0][0] > 0) != (delta > 0):
        signed_qty, open_tick = lots[0]
        close_qty = remaining if remaining < abs(signed_qty) else abs(signed_qty)
        direction = 1 if signed_qty > 0 else -1
        realised += (px - open_tick) * close_qty * rate * direction
        remaining -= close_qty
        if close_qty == abs(signed_qty):
            lots.pop(0)
        else:
            lots[0][0] += delta * close_qty
    if remaining > 0:
        lots.append([delta * remaining, px])
    return realised


def _pack(lots, mark_px, realised, fee_qty, fee, rate, before):
    position = 0
    den = 0
    num = 0
    unrealised = 0
    for signed_qty, open_tick in lots:
        qty = abs(signed_qty)
        position += signed_qty
        den += qty
        num += qty * open_tick
        direction = 1 if signed_qty > 0 else -1
        unrealised += (mark_px - open_tick) * qty * rate * direction
    if den == 0:
        ana, ada = 0, 1
    else:
        d = gcd(abs(num), den)
        ana, ada = num // d, den // d
    fees = fee * fee_qty
    return position, ana, ada, realised, unrealised, fees, realised + unrealised - fees, before


def decide(packet):
    if not _valid(packet):
        return _reject("invalid", "invalid")
    leg = packet["leg"]
    if leg not in TICK_CENTS:
        return _reject("unknown_leg", "unknown_leg")
    rate = TICK_CENTS[leg]

    controls = [rec for rec in packet["events"] if rec[0] == "emergency"]
    if controls:
        latest = sorted(controls, key=lambda rec: rec[1])[-1]
        if latest[2] != "release":
            return _reject("inhibited", "inhibited")

    snap = packet["snapshot"]
    if snap is None:
        return _reject("state_unknown", "missing_snapshot")
    snap_seq, complete, raw_lots = snap
    if complete == 0:
        return _reject("state_unknown", "incomplete_snapshot")
    if packet["unresolved_reports"]:
        return _reject("state_unknown", "unresolved_report")
    fills = sorted([rec for rec in packet["events"] if rec[0] == "fill"], key=lambda rec: rec[1])
    if [rec[1] for rec in fills] != list(range(snap_seq + 1, snap_seq + 1 + len(fills))):
        return _reject("state_unknown", "sequence_gap")

    mark_px, mark_at = packet["mark"]
    if packet["as_of"] - mark_at > packet["max_mark_age"]:
        return _reject("mark_stale", "mark_stale")

    lots = []
    for side, qty, px in raw_lots:
        lots.append([qty if side == "long" else -qty, px])
    realised = 0
    fee_qty = 0
    for _, _, side, qty, px, _seen in fills:
        realised += _feed(lots, side, qty, px, rate)
        fee_qty += qty
    before = sum(signed_qty for signed_qty, _ in lots)

    rside, rqty, rpx, reduce_only = packet["request"]
    blocked = None
    if reduce_only:
        if before == 0:
            blocked = "reduce_only_no_position"
        elif (rside == "buy" and before > 0) or (rside == "sell" and before < 0):
            blocked = "reduce_only_same_side"
        elif rqty > abs(before):
            blocked = "reduce_only_exceeds_position"
    else:
        projected = before + (rqty if rside == "buy" else -rqty)
        if abs(projected) > packet["max_position"]:
            blocked = "position_limit"
    if blocked is None:
        realised += _feed(lots, rside, rqty, rpx, rate)
        fee_qty += rqty
    pos, ana, ada, real, unreal, fees, net, before = _pack(
        lots, mark_px, realised, fee_qty, packet["fee_per_contract_cents"], rate, before)
    return {
        "status": "refused" if blocked else "allowed",
        "action": "refuse" if blocked else "allow",
        "reason": blocked or "ok",
        "position_before": before,
        "position_after": pos,
        "average_entry_num": ana,
        "average_entry_den": ada,
        "realized_pnl_cents": real,
        "unrealized_pnl_cents": unreal,
        "fees_cents": fees,
        "net_pnl_cents": net,
    }
