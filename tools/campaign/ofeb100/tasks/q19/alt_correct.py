"""Rebuild the synthetic ledger using a transition table and a separate admission gate."""

import copy


TRANSITIONS = {
    "ack": ("pending_ack", "working"),
    "reject": ("pending_ack", None),
    "cancel_request": ("working", "pending_cancel"),
    "cancel_ack": ("pending_cancel", None),
    "reduce_ack": ("working", "working"),
}


class Ledger:
    def __init__(self, snapshot):
        self.volume = 0
        self.average_cents = 0
        self.realised_cents = 0
        self.position = snapshot["position_qty"]
        self.pending = {o["order_id"]: copy.deepcopy(o) for o in snapshot["orders"]}
        self.intents = set(snapshot["used_intent_ids"])
        self.executions = {
            e["exec_id"]: (e["order_id"], e["qty"]) for e in snapshot["executions"]
        }

    def append(self, event):
        kind = event["kind"]
        number = event["order_id"]
        order = self.pending.get(number)
        if kind == "submit":
            intent = event["intent_id"]
            if order is not None or intent in self.intents:
                return False
            self.intents.add(intent)
            self.pending[number] = {
                "side": event["side"], "phase": "pending_ack", "leaves_qty": event["qty"]
            }
            return True
        if kind == "fill":
            return self.fill(event, order)
        before, after = TRANSITIONS[kind]
        if order is None or order["phase"] != before:
            return False
        if kind == "reduce_ack":
            if event["leaves_qty"] >= order["leaves_qty"]:
                return False
            order["leaves_qty"] = event["leaves_qty"]
        if after is None:
            del self.pending[number]
        else:
            order["phase"] = after
        return True

    def fill(self, event, order):
        number = event["order_id"]
        qty = event["qty"]
        execution = event["exec_id"]
        identity = (number, qty)
        if "price_ticks" in event:
            identity += (event["price_ticks"],)
        if execution in self.executions:
            return self.executions[execution] == identity
        if order is None or order["phase"] == "pending_ack" or qty > order["leaves_qty"]:
            return False
        self.executions[execution] = identity
        if "price_ticks" in event:
            signed = qty * order["side"]
            value = event["price_ticks"] * 1250
            self.volume += qty
            if signed * self.position >= 0:
                self.average_cents = (abs(self.position) * self.average_cents + qty * value) // (abs(self.position) + qty)
            else:
                self.realised_cents += signed * (self.average_cents - value)
                if qty == abs(self.position):
                    self.average_cents = 0
        self.position += qty * order["side"]
        order["leaves_qty"] -= qty
        if order["leaves_qty"] == 0:
            del self.pending[number]
        return True


def reconstruct(data):
    now = data["decision_time_ns"]

    def visible(record):
        return record["event_time_ns"] <= now and record["recv_time_ns"] <= now

    connections = {}
    for record in data["connections"]:
        if visible(record):
            connections.setdefault(record["epoch"], {})[record["kind"]] = record
    if not connections:
        return None, "disconnected"
    epoch = max(connections)
    connection = connections[epoch]
    if set(connection) != {"connect"}:
        return None, "disconnected"
    start = connection["connect"]["event_time_ns"]

    def eligible(record):
        return record["epoch"] == epoch and record["event_time_ns"] >= start and visible(record)

    journal = [record for record in data["events"] if eligible(record)]
    snapshot_seq = max((record["seq"] for record in journal if record["kind"] == "snapshot"),
                       default=None)
    if snapshot_seq is None:
        return None, "missing_snapshot"

    selected = {}
    has_conflict = False
    for record in journal:
        seq = record["seq"]
        if seq < snapshot_seq or (seq == snapshot_seq and record["kind"] != "snapshot"):
            continue
        payload = dict(record)
        del payload["recv_time_ns"]
        if selected.setdefault(seq, payload) != payload:
            has_conflict = True

    watermark = data["watermark"]
    if watermark is not None and not eligible(watermark):
        watermark = None
    sequences = sorted(selected)
    for expected, actual in enumerate(sequences, snapshot_seq):
        if expected != actual:
            return None, "sequence_gap"
    if watermark is not None and watermark["seq"] > sequences[-1]:
        return None, "sequence_gap"
    if has_conflict:
        return None, "unknown_state"

    ledger = Ledger(selected[snapshot_seq])
    for seq in sequences[1:]:
        if not ledger.append(selected[seq]):
            return None, "unknown_state"
    if watermark is None or watermark["event_time_ns"] < now - data["max_age_ns"]:
        return None, "stale_state"
    return ledger, None


def admission(data, ledger, reservations):
    intent = data["intent"]
    stopped = False
    for control in sorted(data.get("controls", []), key=lambda row: row["serial"]):
        if max(control["event_time_ns"], control["recv_time_ns"]) <= data["decision_time_ns"]:
            stopped = control["kind"] == "halt"
    if stopped:
        return "inhibited"
    submitted = ledger.intents.union(data["sent_intent_ids"])
    if any(order["phase"] == "pending_ack" for order in ledger.pending.values()):
        return "pending_ack"
    if intent["id"] in submitted:
        return "duplicate_intent"
    now = data["decision_time_ns"]
    if now < data["session_open_ns"] or now >= data["session_close_ns"]:
        return "outside_session"

    side = intent["side"]
    exposure = ledger.position * side
    requested = reservations[side] + intent["qty"]
    if intent["mode"] == "reduce":
        return "approved" if requested <= -exposure else "reversal_risk"
    if exposure < 0 or reservations[-side] > 0:
        return "reversal_risk"
    if exposure + requested > data["max_position_qty"]:
        return "size_limit"
    return "approved"


def reconcile(data):
    ledger, reason = reconstruct(data)
    result = dict(action="hold", reason=reason, position_qty=None, position_adjustment_qty=None,
                  buy_leaves_qty=None, sell_leaves_qty=None, send_qty=0)
    if ledger is not None:
        reservations = {1: 0, -1: 0}
        for order in ledger.pending.values():
            reservations[order["side"]] += order["leaves_qty"]
        reason = admission(data, ledger, reservations)
        result.update(reason=reason, position_qty=ledger.position,
                      position_adjustment_qty=ledger.position - data["local_position_qty"],
                      buy_leaves_qty=reservations[1], sell_leaves_qty=reservations[-1])
        if reason == "approved":
            result.update(action="send", send_qty=data["intent"]["qty"])
    if "mark_ticks" in data:
        result["accounting"] = None
        if ledger is not None:
            p = ledger.position
            unrealised = p * (data["mark_ticks"] * 1250 - ledger.average_cents)
            gross = ledger.realised_cents + unrealised
            fees = ledger.volume * 625
            result["accounting"] = dict(
                average_cents=ledger.average_cents,
                realised_cents=ledger.realised_cents,
                unrealised_cents=unrealised,
                gross_cents=gross, cost_cents=fees, net_cents=gross - fees,
                risk_cents=1250 * abs(p))
    return result
