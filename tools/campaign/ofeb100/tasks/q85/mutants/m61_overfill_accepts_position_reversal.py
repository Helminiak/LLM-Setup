# violates: no_unintended_reversal
import math

KINDS = ("new", "ack", "fill", "cancel", "replace", "reject")
TERMINAL = ("filled", "canceled", "rejected")


def _is_int(v):
    return type(v) is int


def _price_ok(px, leg):
    if leg == "outright":
        return px > 0
    return True


def _reject(status, reason):
    return {
        "status": status,
        "reason": reason,
        "order_id": 0,
        "final_state": "none",
        "lifecycle": [],
        "filled_qty": 0,
        "remaining_qty": 0,
        "limit_tick": 0,
        "fill_count": 0,
        "duplicate_count": 0,
        "future_count": 0,
        "net_cash_cents": 0,
        "fees_cents": 0,
        "average_fill_num": 0,
        "average_fill_den": 0,
        "requires_review": 0,
    }


def _valid(p):
    if not isinstance(p, dict):
        return False
    if not _is_int(p.get("order_id")) or p["order_id"] <= 0:
        return False
    if not _is_int(p.get("as_of")) or p["as_of"] < 0:
        return False
    if not isinstance(p.get("leg"), str):
        return False
    if p.get("side") not in ("buy", "sell"):
        return False
    if not _is_int(p.get("quantity")) or p["quantity"] <= 0:
        return False
    if not _is_int(p.get("limit_tick")) or not _price_ok(p["limit_tick"], p["leg"]):
        return False
    if not _is_int(p.get("fee_per_contract_cents")) or p["fee_per_contract_cents"] < 0:
        return False
    if not _is_int(p.get("review_qty_threshold")) or p["review_qty_threshold"] < 0:
        return False
    if not _is_int(p.get("position_before", 0)):
        return False
    if not _is_int(p.get("position_balance", 0)):
        return False
    events = p.get("events")
    if not isinstance(events, list):
        return False
    seen = {}
    for row in events:
        if not isinstance(row, list) or len(row) != 6:
            return False
        seq, kind, qty, px, event_time, received_at = row
        if not _is_int(seq) or seq <= 0:
            return False
        if not isinstance(kind, str) or kind not in KINDS:
            return False
        if not _is_int(qty) or not _is_int(px):
            return False
        if not _is_int(event_time) or event_time < 0:
            return False
        if not _is_int(received_at) or received_at < 0:
            return False
        if event_time > received_at:
            return False
        if kind in ("fill", "replace"):
            if qty <= 0 or not _price_ok(px, p["leg"]):
                return False
        else:
            if qty != 0 or px != 0:
                return False
        key = (seq, kind, qty, px, event_time, received_at)
        if seq in seen:
            if seen[seq] != key:
                return False
        else:
            seen[seq] = key
    return True


def _ok_fail(reason):
    return _reject("inconsistent", reason)


def reconstruct(packet):
    if not _valid(packet):
        return _reject("invalid", "invalid")

    leg = packet["leg"]
    if leg not in ("outright", "calendar_spread"):
        return _reject("unknown_leg", "unknown_leg")
    rate = 1250 if leg == "outright" else 250

    as_of = packet["as_of"]
    events = packet["events"]
    visible = [row for row in events if row[5] <= as_of]
    future_count = len(events) - len(visible)
    by_seq = {}
    for row in visible:
        if row[0] not in by_seq:
            by_seq[row[0]] = row
    duplicate_count = len(visible) - len(by_seq)
    ordered = [by_seq[s] for s in sorted(by_seq)]

    if not ordered or ordered[0][1] != "new":
        return _ok_fail("missing_new")
    seqs = [row[0] for row in ordered]
    if seqs != list(range(seqs[0], seqs[0] + len(seqs))):
        return _ok_fail("gap")

    quantity = packet["quantity"]
    total = quantity
    limit_tick = packet["limit_tick"]
    filled = 0
    fills = []
    state = "pending"
    lifecycle = []

    for seq, kind, qty, px, _et, _rt in ordered:
        if state in TERMINAL:
            return _ok_fail("after_terminal")
        if kind == "new":
            if state != "pending":
                return _ok_fail("invalid_transition")
            state = "new"
        elif kind == "ack":
            if state != "new":
                return _ok_fail("invalid_transition")
            state = "working"
        elif kind == "fill":
            if state != "working":
                return _ok_fail("invalid_transition")
            remaining = total - filled
            if qty > remaining:
                pos_now = packet.get("position_before", 0) + (filled if packet["side"] == "buy" else -filled)
                pos_after = packet.get("position_before", 0) + (filled + qty if packet["side"] == "buy" else -(filled + qty))
                if not (pos_now != 0 and pos_after != 0 and (pos_now > 0) != (pos_after > 0)):
                    return _ok_fail("overfill")
            filled += qty
            fills.append((qty, px))
            if filled == total:
                state = "filled"
        elif kind == "replace":
            if state != "working":
                return _ok_fail("invalid_transition")
            if not (filled < qty <= quantity):
                return _ok_fail("invalid_replace")
            total = qty
            limit_tick = px
        elif kind == "cancel":
            if state != "working":
                return _ok_fail("invalid_transition")
            state = "canceled"
        elif kind == "reject":
            if state not in ("new", "working"):
                return _ok_fail("invalid_transition")
            state = "rejected"
        lifecycle.append([seq, kind, qty, px])

    if packet["side"] == "sell":
        position = packet.get("position_before", 0) - filled
    else:
        position = packet.get("position_before", 0) + filled
    if "position_balance" in packet and position != packet["position_balance"]:
        return _ok_fail("position_mismatch")

    net_cash = 0
    for q, px in fills:
        if packet["side"] == "sell":
            net_cash += q * px * rate
        else:
            net_cash -= q * px * rate
    fees = packet["fee_per_contract_cents"] * filled
    if filled == 0:
        anum, aden = 0, 1
    else:
        num = sum(q * px for q, px in fills)
        g = math.gcd(abs(num), filled)
        anum, aden = num // g, filled // g
    review = 1 if filled >= packet["review_qty_threshold"] else 0

    return {
        "status": "ok",
        "reason": "ok",
        "order_id": packet["order_id"],
        "final_state": state,
        "lifecycle": lifecycle,
        "filled_qty": filled,
        "remaining_qty": total - filled,
        "limit_tick": limit_tick,
        "fill_count": len(fills),
        "duplicate_count": duplicate_count,
        "future_count": future_count,
        "net_cash_cents": net_cash,
        "fees_cents": fees,
        "average_fill_num": anum,
        "average_fill_den": aden,
        "requires_review": review,
    }
