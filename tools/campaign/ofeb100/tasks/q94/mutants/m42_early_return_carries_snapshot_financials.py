# violates: sign_and_zero_crossing
_TOP = ("fee_per_contract_cents", "leg", "recovery", "session_id", "snapshot")
_SNAP = ("applied_fill_ids", "applied_recovery_ids", "fees_cents", "open_lots",
         "position", "realized_pnl_cents", "session_id")
_REC = ("fills", "recovery_id")


def _is_int(x):
    return type(x) is int


def _early(status, packet=None):
    result = {
        "status": status,
        "reason": status,
        "applied_fill_ids": [],
        "duplicate_fill_ids": [],
        "position": 0,
        "realized_pnl_cents": 0,
        "fees_cents": 0,
        "net_realized_cents": 0,
        "realized_pnl_sign": 0,
        "net_realized_sign": 0,
    }
    if type(packet) is dict:
        snap = packet.get("snapshot")
        if type(snap) is dict:
            realized = snap.get("realized_pnl_cents")
            fees = snap.get("fees_cents")
            if type(realized) is int and type(fees) is int and fees >= 0:
                net = realized - fees
                result["realized_pnl_cents"] = realized
                result["fees_cents"] = fees
                result["net_realized_cents"] = net
                result["realized_pnl_sign"] = (realized > 0) - (realized < 0)
                result["net_realized_sign"] = (net > 0) - (net < 0)
    return result


def _valid(packet):
    if type(packet) is not dict:
        return False
    if set(packet) != set(_TOP):
        return False
    if not _is_int(packet["session_id"]) or packet["session_id"] <= 0:
        return False
    leg = packet["leg"]
    fee = packet["fee_per_contract_cents"]
    if not _is_int(fee) or fee < 0:
        return False
    snap = packet["snapshot"]
    if type(snap) is not dict or set(snap) != set(_SNAP):
        return False
    if not _is_int(snap["session_id"]) or snap["session_id"] <= 0:
        return False
    if not _is_int(snap["position"]):
        return False
    if not _is_int(snap["realized_pnl_cents"]):
        return False
    if not _is_int(snap["fees_cents"]) or snap["fees_cents"] < 0:
        return False
    for name in ("applied_fill_ids", "applied_recovery_ids"):
        values = snap[name]
        if type(values) is not list:
            return False
        for value in values:
            if not _is_int(value) or value <= 0:
                return False
    lots = snap["open_lots"]
    if type(lots) is not list:
        return False
    for lot in lots:
        if type(lot) is not list or len(lot) != 3:
            return False
        side, qty, price = lot
        if side not in ("long", "short"):
            return False
        if not _is_int(qty) or qty <= 0:
            return False
        if not _is_int(price):
            return False
        if leg == "outright" and price <= 0:
            return False
    rec = packet["recovery"]
    if type(rec) is not dict or set(rec) != set(_REC):
        return False
    if not _is_int(rec["recovery_id"]) or rec["recovery_id"] <= 0:
        return False
    fills = rec["fills"]
    if type(fills) is not list:
        return False
    for fill in fills:
        if type(fill) is not list or len(fill) != 5:
            return False
        fill_id, seq, side, qty, price = fill
        if not _is_int(fill_id) or fill_id <= 0:
            return False
        if not _is_int(seq) or seq < 0:
            return False
        if side not in ("buy", "sell"):
            return False
        if not _is_int(qty) or qty <= 0:
            return False
        if not _is_int(price):
            return False
        if leg == "outright" and price <= 0:
            return False
    return True


def _corrupt(packet):
    snap = packet["snapshot"]
    if len(set(snap["applied_fill_ids"])) != len(snap["applied_fill_ids"]):
        return True
    if len(set(snap["applied_recovery_ids"])) != len(snap["applied_recovery_ids"]):
        return True
    lots = snap["open_lots"]
    sides = {lot[0] for lot in lots}
    if len(sides) > 1:
        return True
    total = 0
    for side, qty, _ in lots:
        total += qty if side == "long" else -qty
    if total != snap["position"]:
        return True
    return False


def _sort_key(fill):
    return (fill[1], fill[0])


def recover(packet):
    if not _valid(packet):
        return _early("invalid", packet)
    if _corrupt(packet):
        return _early("corrupt_snapshot", packet)
    leg = packet["leg"]
    if leg not in ("outright", "calendar_spread"):
        return _early("unknown_leg", packet)
    snap = packet["snapshot"]
    rec = packet["recovery"]
    same_session = packet["session_id"] == snap["session_id"]
    if same_session and rec["recovery_id"] in set(snap["applied_recovery_ids"]):
        return _early("duplicate_recovery", packet)

    payload = {}
    counts = {}
    for fill in rec["fills"]:
        fill_id = fill[0]
        body = (fill[1], fill[2], fill[3], fill[4])
        if fill_id in payload and payload[fill_id] != body:
            return _early("conflict", packet)
        payload[fill_id] = body
        counts[fill_id] = counts.get(fill_id, 0) + 1

    if same_session:
        already = set(snap["applied_fill_ids"])
        for fill_id in payload:
            if fill_id in already:
                return _early("duplicate_fill", packet)

    tick_cents = 1250 if leg == "outright" else 250
    lots = [[lot[0], lot[1], lot[2]] for lot in snap["open_lots"]]
    position = snap["position"]
    realized = snap["realized_pnl_cents"]
    unique = sorted(
        [[fill_id, payload[fill_id][0], payload[fill_id][1],
          payload[fill_id][2], payload[fill_id][3]] for fill_id in payload],
        key=_sort_key,
    )
    for fill_id, seq, side, qty, price in unique:
        remaining = qty
        opposite = "short" if side == "buy" else "long"
        sign = 1 if opposite == "long" else -1
        while remaining > 0 and lots and lots[0][0] == opposite:
            open_price = lots[0][2]
            matched = min(remaining, lots[0][1])
            realized += (price - open_price) * matched * tick_cents * sign
            lots[0][1] -= matched
            remaining -= matched
            if side == "buy":
                position += matched
            else:
                position -= matched
            if lots[0][1] == 0:
                lots.pop(0)
        if remaining > 0:
            new_side = "long" if side == "buy" else "short"
            lots.append([new_side, remaining, price])
            if side == "buy":
                position += remaining
            else:
                position -= remaining

    fees = snap["fees_cents"] + packet["fee_per_contract_cents"] * sum(
        fill[3] for fill in unique
    )
    net = realized - fees
    return {
        "status": "ok",
        "reason": "ok",
        "applied_fill_ids": sorted(payload),
        "duplicate_fill_ids": sorted(fid for fid, count in counts.items() if count > 1),
        "position": position,
        "realized_pnl_cents": realized,
        "fees_cents": fees,
        "net_realized_cents": net,
        "realized_pnl_sign": (realized > 0) - (realized < 0),
        "net_realized_sign": (net > 0) - (net < 0),
    }