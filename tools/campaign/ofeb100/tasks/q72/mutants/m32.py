# violates: rule 5

RATES = {"outright": 1250, "calendar_spread": 250}


def _zero(status):
    return {
        "status": status,
        "applied": [],
        "duplicates": [],
        "position": 0,
        "realized_pnl_cents": 0,
        "fees_cents": 0,
        "net_realized_cents": 0,
    }


def _valid(records, require_positive_price):
    for rec in records:
        if not isinstance(rec, list) or len(rec) != 5:
            return False
        eid, seq, side, qty, px = rec
        if any(type(v) is not int for v in (eid, seq, qty, px)):
            return False
        if eid <= 0 or seq < 0 or qty <= 0 or side not in ("buy", "sell"):
            return False
        if require_positive_price and px <= 0:
            return False
    return True


def _payload(rec):
    return (rec[1], rec[2], rec[3], rec[4])


def process(packet):
    fee = packet["fee_per_contract_cents"]
    ledger = packet["ledger"]
    incoming = packet["incoming"]
    require_positive_price = packet["leg"] == "outright"
    if (type(fee) is not int or fee < 0 or not _valid(ledger, require_positive_price)
            or not _valid(incoming, require_positive_price)):
        return _zero("invalid")

    canonical = {}
    for rec in ledger:
        if rec[0] in canonical:
            return _zero("corrupt_ledger")
        canonical[rec[0]] = _payload(rec)

    rate = RATES.get(packet["leg"])
    if rate is None:
        return _zero("unknown_leg")

    incoming_first = {}
    for rec in incoming:
        eid = rec[0]
        body = _payload(rec)
        if eid in canonical and body != canonical[eid]:
            return _zero("conflict")
        if eid in incoming_first and body != incoming_first[eid]:
            return _zero("conflict")
        if eid not in incoming_first:
            incoming_first[eid] = body

    retained = []
    retained_ids = set()
    skipped = set()
    for rec in incoming:
        eid = rec[0]
        if eid in canonical or eid in retained_ids:
            skipped.add(eid)
        else:
            retained_ids.add(eid)
            retained.append(rec)

    unique = list(ledger) + list(retained)
    unique.sort(key=lambda rec: (rec[1], rec[0]))

    long_lots = []
    short_lots = []
    realized = 0
    for rec in unique:
        side, qty, px = rec[2], rec[3], rec[4]
        rem = qty
        if side == "buy":
            while rem > 0 and short_lots:
                lot = short_lots[-1]
                matched = rem if rem < lot[0] else lot[0]
                realized += (lot[1] - px) * matched * rate
                rem -= matched
                if matched == lot[0]:
                    short_lots.pop()
                else:
                    lot[0] -= matched
            if rem > 0:
                long_lots.append([rem, px])
        else:
            while rem > 0 and long_lots:
                lot = long_lots[0]
                matched = rem if rem < lot[0] else lot[0]
                realized += (px - lot[1]) * matched * rate
                rem -= matched
                if matched == lot[0]:
                    long_lots.pop(0)
                else:
                    lot[0] -= matched
            if rem > 0:
                short_lots.append([rem, px])

    position = sum(lot[0] for lot in long_lots) - sum(lot[0] for lot in short_lots)
    fees = fee * sum(rec[3] for rec in unique)
    return {
        "status": "ok",
        "applied": sorted(retained_ids),
        "duplicates": sorted(skipped),
        "position": position,
        "realized_pnl_cents": realized,
        "fees_cents": fees,
        "net_realized_cents": realized - fees,
    }
