def _floor_div(numerator, denominator):
    # denominator is always positive here; // floors toward negative infinity
    return numerator // denominator


def _ceil_div(numerator, denominator):
    return -((-numerator) // denominator)


def _lower(a, b):
    # a, b are (numerator, positive denominator) pairs; return the smaller
    return a if a[0] * b[1] <= b[0] * a[1] else b


def _higher(a, b):
    return a if a[0] * b[1] >= b[0] * a[1] else b


def audit(packet):
    def reject(code, lo=0, hi=0):
        return {"status": code, "disposition": "reject",
                "required_lo_cents": lo, "required_hi_cents": hi}

    if bool(packet.get("sessions_overlap")):
        return reject("overlapping_sessions")

    rows = packet["sessions"]
    if len(rows) == 0:
        return reject("invalid_sample")
    seen = set()
    for ident, size, _net in rows:
        if ident in seen or type(size) is not int or size <= 0:
            return reject("invalid_sample")
        seen.add(ident)
    trades_total = 0
    cents_total = 0
    for _ident, size, net in rows:
        trades_total += size
        cents_total += net
    if trades_total != packet["claim_trades"]:
        return reject("invalid_sample")
    if len(rows) < 2:
        return reject("insufficient_sample")

    lo_pair = None
    hi_pair = None
    for _ident, size, net in rows:
        pair = (cents_total - net, trades_total - size)
        lo_pair = pair if lo_pair is None else _lower(lo_pair, pair)
        hi_pair = pair if hi_pair is None else _higher(hi_pair, pair)
    low = _floor_div(lo_pair[0], lo_pair[1])
    high = _ceil_div(hi_pair[0], hi_pair[1])

    band = packet.get("claim_interval")
    if band is None:
        return reject("absent", low, high)
    ok_shape = (isinstance(band, list) and len(band) == 2
                and type(band[0]) is int and type(band[1]) is int
                and band[0] <= band[1])
    if not ok_shape:
        return reject("invalid_interval", low, high)
    if band[0] > low or band[1] < high:
        return reject("understated", low, high)
    return {"status": "adequate", "disposition": "accept",
            "required_lo_cents": low, "required_hi_cents": high}
