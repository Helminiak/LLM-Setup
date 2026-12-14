_TICKS = {"outright": 1250, "calendar_spread": 250}


def _int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _empty(status, reason):
    return {
        "status": status, "reason": reason,
        "observation_count": 0, "correction_count": 0,
        "material_correction_count": 0, "authoritative_flow_cents": 0,
        "naive_flow_cents": 0, "total_correction_delta_cents": 0,
        "flow_sign": 0,
    }


def _packet_ok(packet):
    if not isinstance(packet, dict):
        return False
    leg = packet.get("leg")
    if not isinstance(leg, str) or leg not in _TICKS:
        return False
    as_of = packet.get("as_of")
    if not _int(as_of) or as_of < 0:
        return False
    mat = packet.get("materiality_cents")
    if not _int(mat) or mat < 0:
        return False
    rows = packet.get("records")
    if not isinstance(rows, list) or len(rows) == 0:
        return False
    leg = packet["leg"]
    for row in rows:  # noqa: F821 (validated above)
        if not isinstance(row, list) or len(row) != 6:
            return False
        rid, rev, side, qty, price, when = row
        if not _int(rid) or rid <= 0:
            return False
        if rev is not None and (not _int(rev) or rev < 0):
            return False
        if side != "buy" and side != "sell":
            return False
        if not _int(qty) or qty <= 0:
            return False
        if not _int(price):
            return False
        if leg == "outright" and price <= 0:
            return False
        if not _int(when) or when < 0 or when > as_of:
            return False
    return True


def _cents(side, qty, price, tick):
    return (1 if side == "buy" else -1) * qty * price * tick


def assess(packet):
    if not _packet_ok(packet):
        return _empty("invalid", "invalid")

    tick = _TICKS[packet["leg"]]
    floor = packet["materiality_cents"]
    rows = packet["records"]

    naive = 0
    by_id = {}
    for rid, rev, side, qty, price, when in rows:
        naive += _cents(side, qty, price, tick)
        by_id.setdefault(rid, []).append((rev, side, qty, price))

    has_no_marker = False
    has_conflict = False
    obs_n = 0
    corr_n = 0
    mat_n = 0
    total_delta = 0
    auth = 0

    for rid, group in sorted(by_id.items()):
        distinct = {(side, qty, price) for rev, side, qty, price in group}
        if len(distinct) == 1:
            side, qty, price = list(distinct)[0]
            obs_n += 1
            auth += _cents(side, qty, price, tick)
            continue

        markerless = any(rev is None for rev, _, _, _ in group)
        if markerless:
            has_no_marker = True
            continue

        per_rev = {}
        for rev, side, qty, price in group:
            per_rev.setdefault(rev, set()).add((side, qty, price))
        if any(len(cell) > 1 for cell in per_rev.values()):
            has_conflict = True
            continue

        hi = max(per_rev)
        lo = min(per_rev)
        final = list(per_rev[hi])[0]
        first = list(per_rev[lo])[0]
        obs_n += 1
        corr_n += 1
        final_cents = _cents(final[0], final[1], final[2], tick)
        first_cents = _cents(first[0], first[1], first[2], tick)
        auth += final_cents
        diff = final_cents - first_cents
        total_delta += diff
        if abs(diff) >= floor:
            mat_n += 1

    if has_no_marker:
        return _empty("ambiguous", "ambiguous_no_revision_marker")
    if has_conflict:
        return _empty("ambiguous", "ambiguous_conflicting_revision")

    sign = (auth > 0) - (auth < 0)
    if auth == 0:
        why = "zero_authoritative"
    elif naive == 0:
        why = "zero_naive"
    elif sign != ((naive > 0) - (naive < 0)):
        why = "sign_flipped"
    else:
        why = "sign_preserved"

    return {
        "status": "reconciled", "reason": why,
        "observation_count": obs_n, "correction_count": corr_n,
        "material_correction_count": mat_n,
        "authoritative_flow_cents": auth, "naive_flow_cents": naive,
        "total_correction_delta_cents": total_delta, "flow_sign": sign,
    }
