from math import gcd

OK_KINDS = {"new", "ack", "fill", "replace", "cancel", "reject"}
EVENT_KINDS_WITH_PRICE = {"fill", "replace"}


def _int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _rejected(status, reason):
    return {
        "status": status, "reason": reason, "order_id": 0, "final_state": "none",
        "lifecycle": [], "filled_qty": 0, "remaining_qty": 0, "limit_tick": 0,
        "fill_count": 0, "duplicate_count": 0, "future_count": 0,
        "net_cash_cents": 0, "fees_cents": 0, "average_fill_num": 0,
        "average_fill_den": 0, "requires_review": 0,
    }


def _price_allowed(leg, price):
    return price > 0 if leg == "outright" else True


def _shape_ok(p):
    if not isinstance(p, dict):
        return False
    if not _int(p.get("order_id")) or p["order_id"] < 1:
        return False
    if not _int(p.get("as_of")) or p["as_of"] < 0:
        return False
    if not isinstance(p.get("leg"), str):
        return False
    if p.get("side") not in {"buy", "sell"}:
        return False
    if not _int(p.get("quantity")) or p["quantity"] < 1:
        return False
    limit = p.get("limit_tick")
    if not _int(limit) or not _price_allowed(p["leg"], limit):
        return False
    if not _int(p.get("fee_per_contract_cents")) or p["fee_per_contract_cents"] < 0:
        return False
    if not _int(p.get("review_qty_threshold")) or p["review_qty_threshold"] < 0:
        return False
    if not _int(p.get("position_before")) or not _int(p.get("position_balance")):
        return False
    rows = p.get("events")
    if not isinstance(rows, list):
        return False
    first_by_seq = {}
    for r in rows:
        if not isinstance(r, list) or len(r) != 6:
            return False
        rt = r[5]
        if not _int(rt) or rt < 0:
            return False
        if rt > p["as_of"]:
            continue
        seq, kind, qty, px, et, _rt = r
        if not _int(seq) or seq < 1:
            return False
        if not isinstance(kind, str) or kind not in OK_KINDS:
            return False
        if not _int(qty) or not _int(px) or not _int(et):
            return False
        if et < 0 or et > rt:
            return False
        if kind in EVENT_KINDS_WITH_PRICE:
            if qty < 1 or not _price_allowed(p["leg"], px):
                return False
        elif qty != 0 or px != 0:
            return False
        venue = (seq, kind, qty, px, et)
        if seq in first_by_seq and first_by_seq[seq] != venue:
            return False
        first_by_seq.setdefault(seq, venue)
    return True


def reconstruct(packet):
    if not _shape_ok(packet):
        return _rejected("invalid", "invalid")
    leg = packet["leg"]
    if leg not in ("outright", "calendar_spread"):
        return _rejected("unknown_leg", "unknown_leg")

    unit = 1250 if leg == "outright" else 250
    rows = packet["events"]
    cutoff = packet["as_of"]
    live_rows = [r for r in rows if r[5] <= cutoff]
    ignored = len(rows) - len(live_rows)

    unique = {}
    for r in live_rows:
        unique.setdefault(r[0], r)
    dupes = len(live_rows) - len(unique)
    kept = [unique[k] for k in sorted(unique)]

    if len(kept) == 0 or kept[0][1] != "new":
        return _rejected("inconsistent", "missing_new")
    if any(kept[i][0] != kept[0][0] + i for i in range(len(kept))):
        return _rejected("inconsistent", "gap")

    original = packet["quantity"]
    total = original
    price_limit = packet["limit_tick"]
    done_qty = 0
    executed = []
    stage = "start"
    trace = []

    for seq, kind, qty, px, _e, _r in kept:
        if stage in ("filled", "canceled", "rejected"):
            return _rejected("inconsistent", "after_terminal")
        if kind == "new":
            if stage != "start":
                return _rejected("inconsistent", "invalid_transition")
            stage = "new"
        elif kind == "ack":
            if stage != "new":
                return _rejected("inconsistent", "invalid_transition")
            stage = "working"
        elif kind == "fill":
            if stage != "working":
                return _rejected("inconsistent", "invalid_transition")
            if qty > total - done_qty:
                return _rejected("inconsistent", "overfill")
            done_qty += qty
            executed.append([qty, px])
            if done_qty == total:
                stage = "filled"
        elif kind == "replace":
            if stage != "working":
                return _rejected("inconsistent", "invalid_transition")
            if qty <= done_qty or qty > original:
                return _rejected("inconsistent", "invalid_replace")
            total = qty
            price_limit = px
        elif kind == "cancel":
            if stage != "working":
                return _rejected("inconsistent", "invalid_transition")
            stage = "canceled"
        elif kind == "reject":
            if stage not in ("new", "working"):
                return _rejected("inconsistent", "invalid_transition")
            stage = "rejected"
        trace.append([seq, kind, qty, px])

    moved = done_qty if packet["side"] == "buy" else -done_qty
    if packet["position_before"] + moved != packet["position_balance"]:
        return _rejected("inconsistent", "position_mismatch")

    direction = 1 if packet["side"] == "sell" else -1
    cash = sum(direction * q * p * unit for q, p in executed)
    fees = packet["fee_per_contract_cents"] * done_qty
    if done_qty == 0:
        top, bottom = 0, 1
    else:
        weighted = sum(q * p for q, p in executed)
        d = gcd(abs(weighted), done_qty)
        top, bottom = weighted // d, done_qty // d
    review = int(done_qty >= packet["review_qty_threshold"])
    return {
        "status": "ok", "reason": "ok", "order_id": packet["order_id"],
        "final_state": stage, "lifecycle": trace,
        "filled_qty": done_qty, "remaining_qty": total - done_qty,
        "limit_tick": price_limit, "fill_count": len(executed),
        "duplicate_count": dupes, "future_count": ignored,
        "net_cash_cents": cash, "fees_cents": fees,
        "average_fill_num": top, "average_fill_den": bottom,
        "requires_review": review,
    }
