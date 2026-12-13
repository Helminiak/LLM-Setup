"""Independent implementation of the q18 synthetic execution rules."""

from dataclasses import dataclass
from heapq import heappop, heappush
from operator import itemgetter


@dataclass
class Order:
    side: str
    price_tick: int
    remaining: int
    working: bool = False
    cancel_pending: bool = False

    @property
    def level(self):
        return self.side, self.price_tick


class Simulation:
    def __init__(self):
        self.displayed = {}
        self.orders = {}
        self.queues = {}
        self.actions = []
        self.seen_order_ids = set()
        self.sessions = set()
        self.submitted = 0
        self.cancelled = 0
        self.queue_wait = 0
        self.filled = {"buy": 0, "sell": 0}
        self.fill_count = 0
        self.cashflow_ticks = 0

    def replace_quote(self, quote):
        self.displayed = {
            ("buy", quote["bid_tick"]): quote["bid_qty"],
            ("sell", quote["ask_tick"]): quote["ask_qty"],
        }

    def activate(self, order_id, order):
        order.working = True
        self.queues.setdefault(order.level, {})[order_id] = order

    def restore(self, snapshot):
        self.replace_quote(snapshot)
        self.orders.clear()
        self.queues.clear()
        self.actions.clear()
        self.sessions.add(snapshot["session_id"])
        for row in snapshot.get("active_orders", []):
            order_id = row["order_id"]
            if order_id in self.orders or row["remaining"] <= 0:
                return False
            order = Order(row["side"], row["price_tick"], row["remaining"])
            self.orders[order_id] = order
            self.seen_order_ids.add(order_id)
            self.activate(order_id, order)
        return True

    def process_due(self, time_ns):
        while self.actions and self.actions[0][0] <= time_ns:
            _, _, kind, order_id = heappop(self.actions)
            order = self.orders.get(order_id)
            if order is None:
                continue  # A committed fill may exhaust an order before its cancel is due.
            if kind == "submit":
                self.activate(order_id, order)
            else:
                self.cancelled += order.remaining
                if order.working:
                    del self.queues[order.level][order_id]
                del self.orders[order_id]

    def trade(self, event):
        side = "buy" if event["aggressor"] == "sell" else "sell"
        price_tick = event["price_tick"]
        level = side, price_tick
        displayed = self.displayed.get(level, 0)
        consumed = min(event["qty"], displayed)
        if consumed:
            self.displayed[level] -= consumed

        queue = self.queues.get(level)
        if not queue:
            return
        self.queue_wait += consumed
        quantity = event["qty"] - consumed
        cash_sign = -1 if side == "buy" else 1
        while queue and quantity:
            order_id = next(iter(queue))
            order = queue[order_id]
            filled = min(quantity, order.remaining)
            quantity -= filled
            order.remaining -= filled
            self.filled[side] += filled
            self.fill_count += 1
            self.cashflow_ticks += cash_sign * price_tick * filled
            if order.remaining == 0:
                del queue[order_id]
                del self.orders[order_id]

    def process_event(self, event, latency_ns):
        time_ns = event["event_time_ns"]
        self.process_due(time_ns)
        self.sessions.add(event["session_id"])
        kind = event["kind"]
        if kind == "quote":
            self.replace_quote(event)
        elif kind == "trade":
            self.trade(event)
        else:
            order_id = event["order_id"]
            if kind == "submit":
                if order_id in self.seen_order_ids:
                    return False
                self.seen_order_ids.add(order_id)
                self.orders[order_id] = Order(event["side"], event["price_tick"], event["qty"])
                self.submitted += event["qty"]
            else:
                order = self.orders.get(order_id)
                if order is None or order.cancel_pending:
                    return False
                order.cancel_pending = True
            heappush(self.actions, (time_ns + latency_ns, event["seq"], kind, order_id))
            if latency_ns == 0:
                self.process_due(time_ns)
        return True

    def result(self, recovered, duplicate_count, last_seq, mark_tick,
               tick_value_cents, commission_cents_per_contract_side, slippage_ticks):
        bought = self.filled["buy"]
        sold = self.filled["sell"]
        filled = bought + sold
        position = bought - sold
        gross_cashflow = self.cashflow_ticks * tick_value_cents
        gross_mark_value = position * mark_tick * tick_value_cents
        gross_pnl = gross_cashflow + gross_mark_value
        commission = commission_cents_per_contract_side * filled
        slippage = slippage_ticks * tick_value_cents * filled
        net_pnl = gross_pnl - commission - slippage
        return {
            "status": "recovered" if recovered else "complete",
            "reason": "complete",
            "duplicate_count": duplicate_count,
            "last_seq": last_seq,
            "session_count": len(self.sessions),
            "submitted_contracts": self.submitted,
            "filled_contracts": filled,
            "fill_count": self.fill_count,
            "remaining_contracts": sum(order.remaining for order in self.orders.values()),
            "cancelled_contracts": self.cancelled,
            "buy_filled_contracts": bought,
            "sell_filled_contracts": sold,
            "position_contracts": position,
            "queue_wait_contracts": self.queue_wait,
            "gross_cashflow_cents": gross_cashflow,
            "commission_cents": commission,
            "slippage_cents": slippage,
            "gross_mark_value_cents": gross_mark_value,
            "gross_pnl_cents": gross_pnl,
            "net_pnl_cents": net_pnl,
            "net_expectancy_cents_per_submitted_contract": (
                net_pnl // self.submitted if self.submitted else 0
            ),
        }


def solve(events, snapshots, decision_time_ns, latency_ns, mark_tick, tick_value_cents,
          commission_cents_per_contract_side, slippage_ticks):
    unique = {}
    duplicate_count = 0
    for event in events:
        if max(event["recv_time_ns"], event["decision_time_ns"]) > decision_time_ns:
            continue
        seq = event["seq"]
        if seq not in unique:
            unique[seq] = event
        elif event != unique[seq]:
            return {"status": "abstain", "reason": "conflicting_duplicate"}
        else:
            duplicate_count += 1
    if not unique:
        return {"status": "abstain", "reason": "no_data"}

    recovery = {}
    for snapshot in snapshots:
        recovery.setdefault(snapshot["snapshot_seq"], snapshot)

    segments = [(None, [])]
    expected_seq = 1
    for seq, event in sorted(unique.items()):
        if seq != expected_seq:
            snapshot = recovery.get(seq - 1)
            if snapshot is None:
                return {"status": "abstain", "reason": "unrecovered_gap"}
            segments.append((snapshot, []))
        segments[-1][1].append(event)
        expected_seq = seq + 1

    simulation = Simulation()
    for snapshot, segment in segments:
        if snapshot is not None and not simulation.restore(snapshot):
            return {"status": "abstain", "reason": "invalid_transition"}
        for event in sorted(segment, key=itemgetter("event_time_ns", "seq")):
            if not simulation.process_event(event, latency_ns):
                return {"status": "abstain", "reason": "invalid_transition"}
    simulation.process_due(decision_time_ns)
    return simulation.result(
        len(segments) > 1, duplicate_count, expected_seq - 1, mark_tick,
        tick_value_cents, commission_cents_per_contract_side, slippage_ticks,
    )
