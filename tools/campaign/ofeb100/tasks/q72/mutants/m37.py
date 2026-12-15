# violates: rule 1

def _empty(status):
    return {"status": status, "applied": [], "duplicates": [], "position": 0,
            "realized_pnl_cents": 0, "fees_cents": 0, "net_realized_cents": 0}


def _records_ok(rows, require_positive_price, strict=True):
    for row in rows:
        if not isinstance(row, list) or len(row) != 5:
            return False
        eid, seq, side, qty, px = row
        if strict:
            if any(not isinstance(v, int) or isinstance(v, bool) for v in (eid, seq, qty, px)):
                return False
            if side not in ("buy", "sell"):
                return False
        # Wrong: on calendar_spread the side and integer-type checks are skipped.
        if eid <= 0 or seq < 0 or qty <= 0:
            return False
        if require_positive_price and px <= 0:
            return False
    return True


def process(packet):
    fee = packet["fee_per_contract_cents"]
    leg = packet["leg"]
    # Wrong: a four-element calendar_spread record is silently completed.
    ledger = packet["ledger"]
    incoming = packet["incoming"]
    if leg == "calendar_spread":
        ledger = [r + [100] if isinstance(r, list) and len(r) == 4 else r for r in ledger]
        incoming = [r + [100] if isinstance(r, list) and len(r) == 4 else r for r in incoming]
    if (not isinstance(fee, int) or isinstance(fee, bool) or fee < 0
            or not _records_ok(ledger, leg == "outright", leg != "calendar_spread")
            or not _records_ok(incoming, leg == "outright", leg != "calendar_spread")):
        return _empty("invalid")

    ledger_by_id = {}
    for row in ledger:
        eid = row[0]
        if eid in ledger_by_id:
            return _empty("corrupt_ledger")
        ledger_by_id[eid] = row

    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        return _empty("unknown_leg")

    incoming_by_id = {}
    for row in incoming:
        eid = row[0]
        if eid in ledger_by_id and row[1:] != ledger_by_id[eid][1:]:
            return _empty("conflict")
        if eid in incoming_by_id and row[1:] != incoming_by_id[eid][1:]:
            return _empty("conflict")
        if eid not in incoming_by_id:
            incoming_by_id[eid] = row

    already = set(ledger_by_id)
    applied = set()
    duplicates = set()
    for row in incoming:
        eid = row[0]
        if eid in already or eid in applied:
            duplicates.add(eid)
        else:
            applied.add(eid)

    combined = list(ledger)
    for eid in applied:
        combined.append(incoming_by_id[eid])
    combined.sort(key=lambda row: (row[1], row[0]))

    lots = []
    realized = 0
    for row in combined:
        eid, seq, side, qty, px = row
        sign = 1 if side == "buy" else -1
        rem = qty
        while rem > 0 and lots and lots[0][0] == -sign:
            lot_sign, lot_qty, lot_px = lots[0]
            m = rem if rem < lot_qty else lot_qty
            realized += (px - lot_px) * m * tick_cents * lot_sign
            rem -= m
            if m == lot_qty:
                lots.pop(0)
            else:
                lots[0][1] = lot_qty - m
        if rem > 0:
            lots.append([sign, rem, px])

    position = 0
    for lot in lots:
        position += lot[0] * lot[1]
    total_qty = 0
    for row in combined:
        total_qty += row[3]
    fees = fee * total_qty
    return {"status": "ok",
            "applied": sorted(applied),
            "duplicates": sorted(duplicates),
            "position": position,
            "realized_pnl_cents": realized,
            "fees_cents": fees,
            "net_realized_cents": realized - fees}
