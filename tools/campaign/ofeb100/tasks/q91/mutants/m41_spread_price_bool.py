# violates: invalid_rejection
# q91-03: the integer type check for price_tick is enforced only on the
# outright leg; a calendar_spread leg accepts bool (and int) price_tick,
# so price_tick=true on a spread is reconciled instead of invalid.

def _is_int(v):
    return type(v) is int


def _zero(status, reason):
    return {
        "status": status,
        "reason": reason,
        "observation_count": 0,
        "correction_count": 0,
        "material_correction_count": 0,
        "authoritative_flow_cents": 0,
        "naive_flow_cents": 0,
        "total_correction_delta_cents": 0,
        "flow_sign": 0,
    }


def _tick_cents(leg):
    return 1250 if leg == "outright" else 250


def _signed_notional(side, qty, price_tick, tick_cents):
    sign = 1 if side == "buy" else -1
    return sign * qty * price_tick * tick_cents


def _valid(packet):
    if type(packet) is not dict:
        return False
    leg = packet.get("leg")
    if leg not in ("outright", "calendar_spread"):
        return False
    as_of = packet.get("as_of")
    if not _is_int(as_of) or as_of < 0:
        return False
    materiality = packet.get("materiality_cents")
    if not _is_int(materiality) or materiality < 0:
        return False
    records = packet.get("records")
    if type(records) is not list or not records:
        return False
    for row in records:
        if type(row) is not list or len(row) != 6:
            return False
        rid, rev, side, qty, price_tick, observed_at = row
        if not _is_int(rid) or rid <= 0:
            return False
        if rev is not None and (not _is_int(rev) or rev < 0):
            return False
        if side not in ("buy", "sell"):
            return False
        if not _is_int(qty) or qty <= 0:
            return False
        if leg == "outright":
            if not _is_int(price_tick) or price_tick <= 0:
                return False
        else:
            if type(price_tick) not in (int, bool):
                return False
        if not _is_int(observed_at) or observed_at < 0 or observed_at > as_of:
            return False
    return True


def assess(packet):
    if not _valid(packet):
        return _zero("invalid", "invalid")

    leg = packet["leg"]
    materiality = packet["materiality_cents"]
    records = packet["records"]
    tick = _tick_cents(leg)

    groups = {}
    naive_flow = 0
    for row in records:
        rid, rev, side, qty, price_tick, observed_at = row
        naive_flow += _signed_notional(side, qty, price_tick, tick)
        groups.setdefault(rid, []).append((rev, side, qty, price_tick))

    no_marker = False
    conflict = False
    observation_count = 0
    correction_count = 0
    material_count = 0
    delta_total = 0
    auth_flow = 0

    for rid in sorted(groups):
        rows = groups[rid]
        payloads = {(side, qty, price_tick) for _, side, qty, price_tick in rows}
        if len(payloads) == 1:
            side, qty, price_tick = next(iter(payloads))
            observation_count += 1
            auth_flow += _signed_notional(side, qty, price_tick, tick)
            continue
        if any(rev is None for rev, _, _, _ in rows):
            no_marker = True
            continue
        revmap = {}
        for rev, side, qty, price_tick in rows:
            revmap.setdefault(rev, set()).add((side, qty, price_tick))
        if any(len(cell) > 1 for cell in revmap.values()):
            conflict = True
            continue
        maxrev = max(revmap)
        minrev = min(revmap)
        auth_payload = next(iter(revmap[maxrev]))
        orig_payload = next(iter(revmap[minrev]))
        observation_count += 1
        correction_count += 1
        auth_value = _signed_notional(auth_payload[0], auth_payload[1], auth_payload[2], tick)
        orig_value = _signed_notional(orig_payload[0], orig_payload[1], orig_payload[2], tick)
        auth_flow += auth_value
        delta = auth_value - orig_value
        delta_total += delta
        if abs(delta) >= materiality:
            material_count += 1

    if no_marker:
        return _zero("ambiguous", "ambiguous_no_revision_marker")
    if conflict:
        return _zero("ambiguous", "ambiguous_conflicting_revision")

    if auth_flow > 0:
        flow_sign = 1
    elif auth_flow < 0:
        flow_sign = -1
    else:
        flow_sign = 0

    if auth_flow == 0:
        reason = "zero_authoritative"
    elif naive_flow == 0:
        reason = "zero_naive"
    elif (auth_flow > 0) != (naive_flow > 0):
        reason = "sign_flipped"
    else:
        reason = "sign_preserved"

    return {
        "status": "reconciled",
        "reason": reason,
        "observation_count": observation_count,
        "correction_count": correction_count,
        "material_correction_count": material_count,
        "authoritative_flow_cents": auth_flow,
        "naive_flow_cents": naive_flow,
        "total_correction_delta_cents": delta_total,
        "flow_sign": flow_sign,
    }
