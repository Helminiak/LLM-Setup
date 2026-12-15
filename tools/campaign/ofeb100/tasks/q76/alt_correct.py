"""Independent alternative implementation: explicit per-event dispatch and two-sided lot books."""

RATES = {"outright": 1250, "calendar_spread": 250}
TYPES = ("submit", "replace_request", "replace_ack", "fill", "cancel_ack")


def _rejected(status):
    return {
        "status": status,
        "fills": [],
        "position": 0,
        "realized_pnl_cents": 0,
        "fees_cents": 0,
        "net_realized_cents": 0,
    }


def _int_at_least(value, floor):
    return isinstance(value, int) and not isinstance(value, bool) and value >= floor


def _shape_problem(ev):
    if not isinstance(ev, dict):
        return True
    kind = ev.get("type")
    if not isinstance(kind, str) or kind not in TYPES:
        return True
    common = {"seq", "event_id", "order_id", "type"}
    extra = {
        "submit": {"side", "qty", "price_tick"},
        "replace_request": {"replace_id", "qty", "price_tick"},
        "replace_ack": {"replace_id"},
        "fill": {"fill_id", "qty"},
        "cancel_ack": set(),
    }[kind]
    if set(ev.keys()) != common | extra:
        return True
    if not _int_at_least(ev["seq"], 0) or not _int_at_least(ev["event_id"], 1):
        return True
    if not _int_at_least(ev["order_id"], 1):
        return True
    if kind == "submit":
        return ev["side"] not in ("buy", "sell") or not _int_at_least(ev["qty"], 1) or not _int_at_least(ev["price_tick"], 1)
    if kind == "replace_request":
        return (not _int_at_least(ev["replace_id"], 1) or not _int_at_least(ev["qty"], 1)
                or not _int_at_least(ev["price_tick"], 1))
    if kind == "replace_ack":
        return not _int_at_least(ev["replace_id"], 1)
    if kind == "fill":
        return not _int_at_least(ev["fill_id"], 1) or not _int_at_least(ev["qty"], 1)
    return False


def _account(side_entries, rate):
    """side_entries: chronological list of (fill_id, side, qty, price_tick)."""
    longs = []
    shorts = []
    realized = 0
    for _fid, side, qty, px in side_entries:
        left = qty
        if side == "buy":
            while left and shorts:
                lot = shorts[0]
                take = left if left < lot[0] else lot[0]
                realized += (lot[1] - px) * take * rate
                left -= take
                if take == lot[0]:
                    shorts.pop(0)
                else:
                    lot[0] -= take
            if left:
                longs.append([left, px])
        else:
            while left and longs:
                lot = longs[0]
                take = left if left < lot[0] else lot[0]
                realized += (px - lot[1]) * take * rate
                left -= take
                if take == lot[0]:
                    longs.pop(0)
                else:
                    lot[0] -= take
            if left:
                shorts.append([left, px])
    position = sum(l[0] for l in longs) - sum(l[0] for l in shorts)
    return position, realized


def process(packet):
    if not isinstance(packet, dict) or set(packet.keys()) != {"leg", "fee_per_contract_cents", "events"}:
        return _rejected("invalid")
    fee = packet["fee_per_contract_cents"]
    events = packet["events"]
    if not isinstance(packet["leg"], str) or not _int_at_least(fee, 0) or not isinstance(events, list):
        return _rejected("invalid")

    used_events = set()
    used_fills = set()
    for ev in events:
        if _shape_problem(ev):
            return _rejected("invalid")
        if ev["event_id"] in used_events:
            return _rejected("invalid")
        used_events.add(ev["event_id"])
        if ev["type"] == "fill":
            if ev["fill_id"] in used_fills:
                return _rejected("invalid")
            used_fills.add(ev["fill_id"])

    rate = RATES.get(packet["leg"])
    if rate is None:
        return _rejected("unknown_leg")

    state = {}
    replaces_seen = set()
    fills = []

    def on_submit(ev):
        oid = ev["order_id"]
        if oid in state:
            return "protocol"
        state[oid] = {"side": ev["side"], "price": ev["price_tick"], "remaining": ev["qty"],
                      "waiting": None, "dead": False}
        return None

    def on_request(ev):
        oid = ev["order_id"]
        rec = state.get(oid)
        if rec is None or rec["dead"]:
            return "protocol"
        rid = ev["replace_id"]
        if rid in replaces_seen or rec["waiting"] is not None or rec["remaining"] == 0:
            return "protocol"
        replaces_seen.add(rid)
        rec["waiting"] = (rid, ev["qty"], ev["price_tick"])
        return None

    def on_ack(ev):
        oid = ev["order_id"]
        rec = state.get(oid)
        if rec is None or rec["dead"]:
            return "protocol"
        waiting = rec["waiting"]
        if waiting is None or waiting[0] != ev["replace_id"]:
            return "protocol"
        rec["price"] = waiting[2]
        rec["remaining"] = waiting[1]
        rec["waiting"] = None
        return None

    def on_cancel(ev):
        oid = ev["order_id"]
        rec = state.get(oid)
        if rec is None or rec["dead"]:
            return "protocol"
        if rec["waiting"] is not None:
            return "ambiguous_race"
        if rec["remaining"] == 0:
            return "protocol"
        rec["dead"] = True
        rec["remaining"] = 0
        return None

    def on_fill(ev):
        oid = ev["order_id"]
        rec = state.get(oid)
        if rec is None or rec["dead"]:
            return "protocol"
        if rec["waiting"] is not None:
            return "ambiguous_race"
        if ev["qty"] > rec["remaining"]:
            return "overfill"
        rec["remaining"] -= ev["qty"]
        fills.append((ev["fill_id"], rec["side"], ev["qty"], rec["price"]))
        return None

    handlers = {"submit": on_submit, "replace_request": on_request, "replace_ack": on_ack,
                "cancel_ack": on_cancel, "fill": on_fill}

    for ev in sorted(events, key=lambda e: (e["seq"], e["event_id"])):
        problem = handlers[ev["type"]](ev)
        if problem is not None:
            return _rejected(problem)

    position, realized = _account(fills, rate)
    fees = fee * sum(row[2] for row in fills)
    return {
        "status": "ok",
        "fills": sorted(row[0] for row in fills),
        "position": position,
        "realized_pnl_cents": realized,
        "fees_cents": fees,
        "net_realized_cents": realized - fees,
    }
