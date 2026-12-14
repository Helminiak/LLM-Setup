TOP_KEYS = {"session_id", "leg", "fee_per_contract_cents", "snapshot", "recovery"}
SNAP_KEYS = {"session_id", "position", "realized_pnl_cents", "fees_cents",
             "applied_fill_ids", "applied_recovery_ids", "open_lots"}
REC_KEYS = {"recovery_id", "fills"}


def _int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _reject(status):
    return {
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


def _well_formed(packet):
    if not isinstance(packet, dict) or set(packet) != TOP_KEYS:
        return False
    if not _int(packet["session_id"]) or packet["session_id"] < 1:
        return False
    if not _int(packet["fee_per_contract_cents"]) or packet["fee_per_contract_cents"] < 0:
        return False
    data = packet["snapshot"]
    if not isinstance(data, dict) or set(data) != SNAP_KEYS:
        return False
    if not _int(data["session_id"]) or data["session_id"] < 1:
        return False
    if not _int(data["position"]) or not _int(data["realized_pnl_cents"]):
        return False
    if not _int(data["fees_cents"]) or data["fees_cents"] < 0:
        return False
    for key in ("applied_fill_ids", "applied_recovery_ids"):
        ids = data[key]
        if not isinstance(ids, list):
            return False
        if any(not _int(x) or x < 1 for x in ids):
            return False
    if not isinstance(data["open_lots"], list):
        return False
    for lot in data["open_lots"]:
        if not isinstance(lot, list) or len(lot) != 3:
            return False
        if lot[0] not in ("long", "short"):
            return False
        if not _int(lot[1]) or lot[1] < 1 or not _int(lot[2]):
            return False
        if packet["leg"] == "outright" and lot[2] <= 0:
            return False
    recovery = packet["recovery"]
    if not isinstance(recovery, dict) or set(recovery) != REC_KEYS:
        return False
    if not _int(recovery["recovery_id"]) or recovery["recovery_id"] < 1:
        return False
    if not isinstance(recovery["fills"], list):
        return False
    for fill in recovery["fills"]:
        if not isinstance(fill, list) or len(fill) != 5:
            return False
        fid, seq, side, qty, price = fill
        if not _int(fid) or fid < 1 or not _int(seq) or seq < 0:
            return False
        if side not in ("buy", "sell"):
            return False
        if not _int(qty) or qty < 1 or not _int(price):
            return False
        if packet["leg"] == "outright" and price <= 0:
            return False
    return True


def recover(packet):
    if not _well_formed(packet):
        return _reject("invalid")
    snap = packet["snapshot"]
    fill_ids = snap["applied_fill_ids"]
    rec_ids = snap["applied_recovery_ids"]
    if len(fill_ids) != len(set(fill_ids)) or len(rec_ids) != len(set(rec_ids)):
        return _reject("corrupt_snapshot")
    lot_sides = {lot[0] for lot in snap["open_lots"]}
    if len(lot_sides) > 1:
        return _reject("corrupt_snapshot")
    signed = sum(lot[1] if lot[0] == "long" else -lot[1] for lot in snap["open_lots"])
    if signed != snap["position"]:
        return _reject("corrupt_snapshot")
    if packet["leg"] not in ("outright", "calendar_spread"):
        return _reject("unknown_leg")
    rec = packet["recovery"]
    scoped = packet["session_id"] == snap["session_id"]
    if scoped and rec["recovery_id"] in set(rec_ids):
        return _reject("duplicate_recovery")

    by_id = {}
    frequency = {}
    for fid, seq, side, qty, price in rec["fills"]:
        body = (seq, side, qty, price)
        if fid in by_id and by_id[fid] != body:
            return _reject("conflict")
        by_id[fid] = body
        frequency[fid] = frequency.get(fid, 0) + 1
    if scoped:
        old = set(fill_ids)
        if any(fid in old for fid in by_id):
            return _reject("duplicate_fill")

    factor = {"outright": 1250, "calendar_spread": 250}[packet["leg"]]
    queue = [["long" if s == "long" else "short", q, p] for s, q, p in snap["open_lots"]]
    position = snap["position"]
    realized = snap["realized_pnl_cents"]
    ordered = sorted(
        ((fid, body[0], body[1], body[2], body[3]) for fid, body in by_id.items()),
        key=lambda row: (row[1], row[0]),
    )
    for fid, seq, side, qty, price in ordered:
        left = qty
        closing = "short" if side == "buy" else "long"
        multiplier = 1 if closing == "long" else -1
        while left and queue and queue[0][0] == closing:
            opened_at = queue[0][2]
            take = min(left, queue[0][1])
            realized += (price - opened_at) * take * factor * multiplier
            queue[0][1] -= take
            left -= take
            position += take if side == "buy" else -take
            if queue[0][1] == 0:
                queue.pop(0)
        if left:
            queue.append(["long" if side == "buy" else "short", left, price])
            position += left if side == "buy" else -left

    fees = snap["fees_cents"] + packet["fee_per_contract_cents"] * sum(
        body[2] for body in by_id.values()
    )
    net = realized - fees
    return {
        "status": "ok",
        "reason": "ok",
        "applied_fill_ids": sorted(by_id),
        "duplicate_fill_ids": sorted(k for k, v in frequency.items() if v > 1),
        "position": position,
        "realized_pnl_cents": realized,
        "fees_cents": fees,
        "net_realized_cents": net,
        "realized_pnl_sign": (realized > 0) - (realized < 0),
        "net_realized_sign": (net > 0) - (net < 0),
    }
