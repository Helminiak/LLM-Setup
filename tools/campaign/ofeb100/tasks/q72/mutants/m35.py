# violates: rule 1

def _empty(status):
    return {"status": status, "applied": [], "duplicates": [], "position": 0,
            "realized_pnl_cents": 0, "fees_cents": 0, "net_realized_cents": 0}


def _records_ok(rows, require_positive_price):
    for row in rows:
        if not isinstance(row, list) or len(row) != 5:
            return False
        eid, seq, side, qty, px = row
        # Wrong: bool exec_id/seq are accepted and float qty is accepted.
        if isinstance(eid, float) or isinstance(seq, float):
            return False
        if isinstance(qty, bool):
            return False
        if not isinstance(px, int) or isinstance(px, bool):
            return False
        if eid <= 0 or seq < 0 or side not in ("buy", "sell") or qty <= 0:
            return False
        if require_positive_price and px <= 0:
            return False
    return True


def process(packet):
    fee = packet["fee_per_contract_cents"]
    ledger = packet["ledger"]
    incoming = packet["incoming"]
    leg = packet["leg"]
    if (not isinstance(fee, int) or isinstance(fee, bool) or fee < 0
            or not _records_ok(ledger, leg == "outright")
            or not _records_ok(incoming, leg == "outright")):
        return _empty("invalid")
    # Keep the deliberately wrong accepted float qty JSON-native by truncating it.
    ledger = [[r[0], r[1], r[2], int(r[3]), r[4]] for r in ledger]
    incoming = [[r[0], r[1], r[2], int(r[3]), r[4]] for r in incoming]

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
