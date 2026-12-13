"""Independent implementation of the Q18 synthetic execution contract."""

from heapq import heappop, heappush


def _quote_depth(record):
    bid, ask = record.get("bid_tick"), record.get("ask_tick")
    bid_qty, ask_qty = record.get("bid_qty"), record.get("ask_qty")
    if not all(type(value) is int for value in (bid, ask, bid_qty, ask_qty)):
        return None
    if bid > ask or bid_qty < 0 or ask_qty < 0:
        return None
    return {("buy", bid): bid_qty, ("sell", ask): ask_qty}


def _valid_order(record, quantity_field):
    quantity = record.get(quantity_field)
    return (
        isinstance(record.get("order_id"), str)
        and record.get("side") in ("buy", "sell")
        and type(record.get("price_tick")) is int
        and type(quantity) is int
        and quantity > 0
    )


class _Simulation:
    def __init__(self, tick_value_cents):
        self.tick_value_cents = tick_value_cents
        self.depth = {}
        self.queues = {}
        self.working_levels = {}
        self.known_orders = set()
        self.pending = []
        self.sessions = set()
        self.submitted = 0
        self.cancelled = 0
        self.queue_wait = 0
        self.fill_count = 0
        self.buy_filled = 0
        self.sell_filled = 0
        self.cashflow = 0

    def activate(self, order, quantity):
        level = (order["side"], order["price_tick"])
        order_id = order["order_id"]
        self.queues.setdefault(level, {})[order_id] = quantity
        self.working_levels[order_id] = level

    def restore(self, snapshot):
        depth = _quote_depth(snapshot)
        if depth is None:
            return False
        self.depth = depth
        self.pending.clear()
        self.queues.clear()
        self.working_levels.clear()
        for order in snapshot.get("active_orders", ()):
            if not _valid_order(order, "remaining") or order["order_id"] in self.working_levels:
                return False
            self.activate(order, order["remaining"])
            self.known_orders.add(order["order_id"])
        self.sessions.add(snapshot["session_id"])
        return True

    def apply_action(self, event):
        if event["kind"] == "submit":
            self.activate(event, event["qty"])
        else:
            order_id = event["order_id"]
            level = self.working_levels.pop(order_id, None)
            if level is not None:
                self.cancelled += self.queues[level].pop(order_id)

    def apply_due(self, event_time):
        while self.pending and self.pending[0][0] <= event_time:
            _, _, action = heappop(self.pending)
            self.apply_action(action)

    def trade(self, event):
        aggressor = event.get("aggressor")
        price, quantity = event.get("price_tick"), event.get("qty")
        if aggressor not in ("buy", "sell") or type(price) is not int:
            return False
        if type(quantity) is not int or quantity <= 0:
            return False

        side = "buy" if aggressor == "sell" else "sell"
        level = (side, price)
        queue = self.queues.get(level)
        displayed = self.depth.get(level, 0)
        consumed = min(quantity, displayed)
        if consumed:
            self.depth[level] = displayed - consumed
        if not queue:
            return True
        self.queue_wait += consumed
        quantity -= consumed

        while quantity and queue:
            order_id = next(iter(queue))
            remaining = queue[order_id]
            filled = min(quantity, remaining)
            if filled == remaining:
                del queue[order_id]
                del self.working_levels[order_id]
            else:
                queue[order_id] = remaining - filled
            quantity -= filled
            self.fill_count += 1
            cash = price * filled * self.tick_value_cents
            if side == "buy":
                self.buy_filled += filled
                self.cashflow -= cash
            else:
                self.sell_filled += filled
                self.cashflow += cash
        return True

    def process(self, event, latency_ns):
        self.apply_due(event["event_time_ns"])
        kind = event["kind"]
        if kind == "quote":
            depth = _quote_depth(event)
            if depth is None:
                return False
            self.depth = depth
        elif kind == "trade":
            if not self.trade(event):
                return False
        elif kind in ("submit", "cancel"):
            order_id = event.get("order_id")
            if not isinstance(order_id, str):
                return False
            if kind == "submit":
                if order_id in self.known_orders or not _valid_order(event, "qty"):
                    return False
                self.known_orders.add(order_id)
                self.submitted += event["qty"]
            elif order_id not in self.known_orders:
                return False

            if latency_ns == 0:
                self.apply_action(event)
            else:
                effective_time = event["event_time_ns"] + latency_ns
                heappush(self.pending, (effective_time, event["seq"], event))
        else:
            return False
        self.sessions.add(event["session_id"])
        return True

    def result(self, mark_tick, commission_per_contract, slippage_ticks):
        filled = self.buy_filled + self.sell_filled
        position = self.buy_filled - self.sell_filled
        commission = commission_per_contract * filled
        slippage = slippage_ticks * self.tick_value_cents * filled
        mark_value = position * mark_tick * self.tick_value_cents
        gross_pnl = self.cashflow + mark_value
        net_pnl = gross_pnl - commission - slippage
        working = sum(sum(queue.values()) for queue in self.queues.values())
        pending = sum(event["qty"] for _, _, event in self.pending if event["kind"] == "submit")
        return {
            "session_count": len(self.sessions),
            "submitted_contracts": self.submitted,
            "filled_contracts": filled,
            "fill_count": self.fill_count,
            "remaining_contracts": working + pending,
            "cancelled_contracts": self.cancelled,
            "buy_filled_contracts": self.buy_filled,
            "sell_filled_contracts": self.sell_filled,
            "position_contracts": position,
            "queue_wait_contracts": self.queue_wait,
            "gross_cashflow_cents": self.cashflow,
            "commission_cents": commission,
            "slippage_cents": slippage,
            "gross_mark_value_cents": mark_value,
            "gross_pnl_cents": gross_pnl,
            "net_pnl_cents": net_pnl,
            "net_expectancy_cents_per_submitted_contract": net_pnl // self.submitted if self.submitted else 0,
        }


def solve(
    events, snapshots, decision_time_ns, latency_ns, mark_tick, tick_value_cents,
    commission_cents_per_contract_side, slippage_ticks,
):
    unique = {}
    duplicate_count = 0
    for event in events:
        if event["recv_time_ns"] > decision_time_ns or event["decision_time_ns"] > decision_time_ns:
            continue
        seq = event["seq"]
        if seq not in unique:
            unique[seq] = event
        elif unique[seq] == event:
            duplicate_count += 1
        else:
            return {"status": "abstain", "reason": "conflicting_duplicate"}
    if not unique:
        return {"status": "abstain", "reason": "no_data"}

    snapshots_by_seq = {}
    for snapshot in snapshots:
        snapshots_by_seq.setdefault(snapshot["snapshot_seq"], snapshot)
    simulation = _Simulation(tick_value_cents)
    last_seq = 0
    status = "complete"
    for seq in sorted(unique):
        if seq != last_seq + 1:
            snapshot = snapshots_by_seq.get(seq - 1)
            if snapshot is None:
                return {"status": "abstain", "reason": "unrecovered_gap"}
            if not simulation.restore(snapshot):
                return {"status": "abstain", "reason": "invalid_transition"}
            status = "recovered"
        if not simulation.process(unique[seq], latency_ns):
            return {"status": "abstain", "reason": "invalid_transition"}
        last_seq = seq

    return {
        "status": status,
        "reason": "complete",
        "duplicate_count": duplicate_count,
        "last_seq": last_seq,
        **simulation.result(mark_tick, commission_cents_per_contract_side, slippage_ticks),
    }
