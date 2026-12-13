# violates: emergency_inhibition
"""Recover the authoritative order ledger and evaluate one candidate intent."""


def visible(record, decision):
    return max(record["event_time_ns"], record["recv_time_ns"]) <= decision


def conflict(copies):
    payloads = [{key: value for key, value in copy.items() if key != "recv_time_ns"} for copy in copies]
    return any(payload != payloads[0] for payload in payloads[1:])


def account(book, position, side, qty, ticks):
    value = ticks * 1250
    book["cost_cents"] += qty * 625
    avg = book["average_cents"]
    if position * side >= 0:
        book["average_cents"] = (abs(position) * avg + qty * value) // (abs(position) + qty)
    else:
        book["realised_cents"] += side * qty * (avg - value)
        if qty == abs(position):
            book["average_cents"] = 0


def replay(snapshot, deltas):
    book = dict(average_cents=0, realised_cents=0, cost_cents=0)
    position = snapshot["position_qty"]
    orders = {order["order_id"]: dict(order) for order in snapshot["orders"]}
    used = set(snapshot["used_intent_ids"])
    executions = {
        item["exec_id"]: (item["order_id"], item["qty"])
        for item in snapshot["executions"]
    }
    for delta in deltas:
        kind = delta["kind"]
        order_id = delta["order_id"]
        order = orders.get(order_id)
        if kind == "fill":
            key = delta["exec_id"]
            identity = order_id, delta["qty"]
            if "price_ticks" in delta:
                identity += (delta["price_ticks"],)
            if key in executions:
                if executions[key] != identity:
                    return None
                continue
        if kind == "submit":
            intent_id = delta["intent_id"]
            if order is not None or intent_id in used:
                return None
            used.add(intent_id)
            orders[order_id] = {
                "order_id": order_id, "intent_id": intent_id, "side": delta["side"],
                "leaves_qty": delta["qty"], "phase": "pending_ack",
            }
            continue
        if order is None:
            return None
        phase = order["phase"]
        if kind == "ack" and phase == "pending_ack":
            order["phase"] = "working"
        elif kind == "reject" and phase == "pending_ack":
            del orders[order_id]
        elif kind == "cancel_request" and phase == "working":
            order["phase"] = "pending_cancel"
        elif kind == "cancel_ack" and phase == "pending_cancel":
            del orders[order_id]
        elif kind == "reduce_ack" and phase == "working" and delta["leaves_qty"] < order["leaves_qty"]:
            order["leaves_qty"] = delta["leaves_qty"]
        elif kind == "fill" and phase in ("working", "pending_cancel") and delta["qty"] <= order["leaves_qty"]:
            executions[key] = identity
            if "price_ticks" in delta:
                account(book, position, order["side"], delta["qty"], delta["price_ticks"])
            position += order["side"] * delta["qty"]
            order["leaves_qty"] -= delta["qty"]
            if not order["leaves_qty"]:
                del orders[order_id]
        else:
            return None
    return position, orders, used, book


def reconstruct(data):
    decision = data["decision_time_ns"]
    connections = [c for c in data["connections"] if visible(c, decision)]
    if not connections:
        return "disconnected", None
    epoch = max(c["epoch"] for c in connections)
    current = {c["kind"]: c for c in connections if c["epoch"] == epoch}
    if "connect" not in current or "disconnect" in current:
        return "disconnected", None
    connect_time = current["connect"]["event_time_ns"]

    def eligible(record):
        return record["epoch"] == epoch and connect_time <= record["event_time_ns"] and visible(record, decision)

    snapshots = {}
    deltas = {}
    for event in data["events"]:
        if eligible(event):
            book = snapshots if event["kind"] == "snapshot" else deltas
            book.setdefault(event["seq"], []).append(event)
    if not snapshots:
        return "missing_snapshot", None

    base = max(snapshots)
    suffix = sorted(seq for seq in deltas if seq > base)
    watermark = data["watermark"]
    if watermark is not None and not eligible(watermark):
        watermark = None
    target = max(base, suffix[-1] if suffix else base, watermark["seq"] if watermark else base)
    if len(suffix) != target - base:
        return "sequence_gap", None
    if conflict(snapshots[base]) or any(conflict(deltas[seq]) for seq in suffix):
        return "unknown_state", None
    state = replay(snapshots[base][0], (deltas[seq][0] for seq in suffix))
    if state is None:
        return "unknown_state", None
    if watermark is None or decision - watermark["event_time_ns"] > data["max_age_ns"]:
        return "stale_state", None
    return None, state


def admit(data, position, orders, used, leaves):
    controls = [c for c in data.get("controls", []) if visible(c, data["decision_time_ns"]) and data["decision_time_ns"] - c["event_time_ns"] <= data["max_age_ns"]]
    if controls and max(controls, key=lambda c: c["serial"])["kind"] == "halt":
        return "inhibited"
    if any(order["phase"] == "pending_ack" for order in orders.values()):
        return "pending_ack"
    intent = data["intent"]
    if intent["id"] in used or intent["id"] in data["sent_intent_ids"]:
        return "duplicate_intent"
    if not data["session_open_ns"] <= data["decision_time_ns"] < data["session_close_ns"]:
        return "outside_session"
    side = intent["side"]
    qty = intent["qty"]
    signed_position = side * position
    if intent["mode"] == "reduce":
        if signed_position >= 0 or leaves[side] + qty > abs(position):
            return "reversal_risk"
    else:
        if signed_position < 0 or leaves[-side]:
            return "reversal_risk"
        if abs(position) + leaves[side] + qty > data["max_position_qty"]:
            return "size_limit"
    return "approved"


def reconcile(data):
    reason, state = reconstruct(data)
    result = dict.fromkeys(
        ("position_qty", "position_adjustment_qty", "buy_leaves_qty", "sell_leaves_qty")
    )
    if "mark_ticks" in data:
        result["accounting"] = None
    if state is None:
        return dict(result, action="hold", reason=reason, send_qty=0)

    position, orders, used, book = state
    leaves = {1: 0, -1: 0}
    for order in orders.values():
        leaves[order["side"]] += order["leaves_qty"]
    reason = admit(data, position, orders, used, leaves)
    approved = reason == "approved"
    if "mark_ticks" in data:
        book["risk_cents"] = abs(position) * 1250
        book["unrealised_cents"] = position * (data["mark_ticks"] * 1250 - book["average_cents"])
        book["gross_cents"] = book["realised_cents"] + book["unrealised_cents"]
        book["net_cents"] = book["gross_cents"] - book["cost_cents"]
    return dict(
        **({"accounting": book} if "mark_ticks" in data else {}),
        action="send" if approved else "hold", reason=reason,
        position_qty=position, position_adjustment_qty=position - data["local_position_qty"],
        buy_leaves_qty=leaves[1], sell_leaves_qty=leaves[-1],
        send_qty=data["intent"]["qty"] if approved else 0,
    )
