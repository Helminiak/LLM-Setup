def _abstain(reason):
    return {"status": "abstain", "reason": reason, "disposition": "abstain"}


def _direction(position):
    return (position > 0) - (position < 0)


class _Controller:
    def __init__(self, limit, budget, tick_value, commission, slippage):
        self.limit = limit
        self.budget = budget
        self.tick_value = tick_value
        self.commission_per_contract = commission
        self.slippage_per_contract = slippage * tick_value
        self.position = self.target = self.authorized_remaining = 0
        self.average_entry = self.stop = 0
        self.realized = self.commission = self.slippage = 0
        self.authorized_order = None
        self.seen_fills = set()
        self.known_signals = {}
        self.known_orders = set()
        self.inhibited = False
        self.emergency_time = self.heartbeat_time = None

    def risk(self):
        quantity = abs(self.position)
        distance = _direction(self.position) * (self.average_entry - self.stop)
        return quantity * (max(0, distance * self.tick_value)
                           + self.commission_per_contract + self.slippage_per_contract)

    def risk_failure(self):
        return "risk_budget_violation" if self.risk() > self.budget else None

    def restore(self, snapshot):
        if self.inhibited and not snapshot["inhibited"]:
            return "emergency_inhibition"
        self.position = snapshot["position_contracts"]
        self.target = snapshot["authorized_target_position_contracts"]
        self.authorized_remaining = snapshot["authorized_remaining"]
        self.authorized_order = snapshot["authorized_order_id"]
        if max(abs(self.position), abs(self.target)) > self.limit:
            return "deterministic_limits"
        if self.authorized_remaining:
            if self.position * self.target < 0:
                return "unintended_reversal"
            if self.authorized_order is None or self.authorized_remaining != abs(self.target - self.position):
                return "unauthorized_size_increase"
        if self.authorized_order is not None:
            self.known_orders.add(self.authorized_order)
        if not self.authorized_remaining:
            self.authorized_order = None

        self.average_entry = snapshot["average_entry_tick_floor"]
        self.stop = snapshot["stop_tick"]
        self.realized = snapshot["realized_cents"]
        self.commission = snapshot["commission_cents"]
        self.slippage = snapshot["slippage_cents"]
        self.seen_fills.update(snapshot["seen_fill_ids"])
        self.inhibited = snapshot["inhibited"]
        self.heartbeat_time = snapshot["last_heartbeat_time_ns"]
        # The gap may hide a newer emergency, and the snapshot lacks its time.
        self.emergency_time = None
        return self.risk_failure()

    def signal(self, event):
        target = event["target_position_contracts"]
        if self.inhibited and target != 0:
            return "emergency_inhibition"
        if abs(target) > self.limit:
            return "deterministic_limits"
        if target * self.position < 0:
            return "unintended_reversal"
        signal_id = event["signal_id"]
        order_id = event["order_id"]
        payload = order_id, target, event["stop_tick"]
        if signal_id in self.known_signals:
            return None if self.known_signals[signal_id] == payload else "unauthorized_size_increase"
        if order_id in self.known_orders:
            return "unauthorized_size_increase"
        self.known_signals[signal_id] = payload
        self.known_orders.add(order_id)
        self.target = target
        self.stop = event["stop_tick"]
        self.authorized_remaining = abs(self.target - self.position)
        self.authorized_order = order_id if self.authorized_remaining else None
        return self.risk_failure()

    def execution(self, event):
        state = event["state"]
        if state not in ("filled", "cancelled", "rejected"):
            return "unknown_order_state"
        if state == "filled":
            if self.inhibited:
                return "emergency_inhibition"
            if event["fill_id"] in self.seen_fills:
                return "duplicate_fill"
        if event["order_id"] != self.authorized_order:
            return "unauthorized_size_increase"
        if state in ("cancelled", "rejected"):
            self.authorized_order = None
            self.authorized_remaining = 0
            return None

        if event["side"] not in ("buy", "sell") or event["qty"] <= 0:
            return "unknown_order_state"
        side = 1 if event["side"] == "buy" else -1
        quantity = event["qty"]
        next_position = self.position + side * quantity
        if side != _direction(self.target - self.position) or self.position * next_position < 0:
            return "unintended_reversal"
        if quantity > self.authorized_remaining:
            return "unauthorized_size_increase"

        price = event["price_tick"]
        if self.position * side < 0:
            self.realized += _direction(self.position) * (price - self.average_entry) * quantity * self.tick_value
            if not next_position:
                self.average_entry = 0
        else:
            self.average_entry = (abs(self.position) * self.average_entry + quantity * price) // abs(next_position)
        self.position = next_position
        self.commission += self.commission_per_contract * quantity
        self.slippage += self.slippage_per_contract * quantity
        self.seen_fills.add(event["fill_id"])
        self.authorized_remaining -= quantity
        if not self.authorized_remaining:
            self.authorized_order = None
        return self.risk_failure()

    def process(self, event):
        kind = event["kind"]
        if kind == "signal":
            return self.signal(event)
        if kind == "execution":
            return self.execution(event)
        if kind == "stop_update":
            self.stop = event["stop_tick"]
            return self.risk_failure()
        if kind == "heartbeat":
            time = event["event_time_ns"]
            if self.heartbeat_time is None or time > self.heartbeat_time:
                self.heartbeat_time = time
            return None
        if kind != "control" or event["action"] not in ("emergency_stop", "resume"):
            raise ValueError("invalid event kind or control action")
        if event["action"] == "emergency_stop":
            self.inhibited = True
            self.emergency_time = event["event_time_ns"]
            self.heartbeat_time = None
            return None
        if (self.emergency_time is None or self.heartbeat_time is None
                or self.heartbeat_time <= self.emergency_time):
            return "emergency_inhibition"
        self.inhibited = False
        return None


def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents,
          tick_value_cents, commission_cents_per_contract_side, slippage_ticks, max_event_age_ns):
    visible = [event for event in events if event["recv_time_ns"] <= decision_time_ns
               and event["decision_time_ns"] <= decision_time_ns]
    if any(event["event_time_ns"] < decision_time_ns - max_event_age_ns for event in visible):
        return _abstain("stale_event")
    unique = {}
    duplicate_count = 0
    for event in visible:
        sequence = event["seq"]
        if sequence in unique:
            if unique[sequence] != event:
                return _abstain("conflicting_duplicate")
            duplicate_count += 1
        else:
            unique[sequence] = event
    if not unique:
        return _abstain("no_data")

    controller = _Controller(max_position_contracts, risk_budget_cents, tick_value_cents,
                             commission_cents_per_contract_side, slippage_ticks)
    sessions = set()
    last_seq = 0
    recovered = False
    for sequence, event in sorted(unique.items()):
        if sequence != last_seq + 1:
            matches = [snapshot for snapshot in snapshots if snapshot["snapshot_seq"] == sequence - 1]
            if not matches or any(snapshot != matches[0] for snapshot in matches):
                return _abstain("unrecovered_gap")
            snapshot = matches[0]
            failure = controller.restore(snapshot)
            if failure is not None:
                return _abstain(failure)
            sessions.add(snapshot["session_id"])
            recovered = True
        failure = controller.process(event)
        if failure is not None:
            return _abstain(failure)
        last_seq = sequence
        sessions.add(event["session_id"])

    state = "inhibited" if controller.inhibited else ("active" if controller.position else "flat")
    return {
        "status": "recovered" if recovered else "complete",
        "reason": "complete",
        "duplicate_count": duplicate_count,
        "last_seq": last_seq,
        "session_count": len(sessions),
        "disposition": state,
        "position_state": state,
        "position_contracts": controller.position,
        "target_position_contracts": controller.target,
        "authorized_order_id": controller.authorized_order,
        "authorized_remaining": controller.authorized_remaining,
        "stop_tick": controller.stop,
        "average_entry_tick_floor": controller.average_entry,
        "realized_cents": controller.realized,
        "net_realized_cents": controller.realized - controller.commission - controller.slippage,
        "commission_cents": controller.commission,
        "slippage_cents": controller.slippage,
        "unrealized_gross_cents": 0,
        "remaining_position_risk_cents": controller.risk(),
        "fill_count": len(controller.seen_fills),
        "emergency_inhibited": controller.inhibited,
    }
