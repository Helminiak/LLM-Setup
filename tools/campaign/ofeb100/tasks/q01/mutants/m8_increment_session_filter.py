# violates: session_isolation
# [OWNER] Defect under test. Filter snapshots by session but apply increments from every session.
def unavailable(status, next_seq=None):
    return {
        "status": status,
        "next_seq": next_seq,
        "bids": None,
        "asks": None,
        "ahead_qty": None,
    }


class Book:
    def __init__(self, orders):
        self.orders = {}
        self.levels = {"bid": {}, "ask": {}}
        for order in orders:
            self.add(order["order_id"], order["side"], order["price_ticks"], order["qty"])

    def add(self, oid, side, ticks, qty):
        self.orders[oid] = (side, ticks)
        self.levels[side].setdefault(ticks, {})[oid] = qty

    def remove(self, oid):
        side, ticks = self.orders.pop(oid)
        level = self.levels[side][ticks]
        del level[oid]
        if not level:
            del self.levels[side][ticks]

    def apply(self, event):
        kind = event["kind"]
        if kind == "trade_correction":
            return
        oid = event["order_id"]
        if kind == "add":
            self.add(oid, event["side"], event["price_ticks"], event["qty"])
            return
        if kind == "cancel":
            self.remove(oid)
            return

        side, ticks = self.orders[oid]
        level = self.levels[side][ticks]
        if kind == "execute":
            remaining = level[oid] - event["qty"]
            if remaining:
                level[oid] = remaining
            else:
                self.remove(oid)
            return

        new_price, new_qty = event["price_ticks"], event["qty"]
        if new_price == ticks and new_qty <= level[oid]:
            level[oid] = new_qty
        else:
            self.remove(oid)
            self.add(oid, side, new_price, new_qty)

    def report(self, next_seq, probes):
        result = {"status": "LIVE", "next_seq": next_seq, "ahead_qty": dict.fromkeys(probes)}
        ahead = result["ahead_qty"]
        for side, output_key in (("bid", "bids"), ("ask", "asks")):
            result[output_key] = []
            for ticks in sorted(self.levels[side], reverse=side == "bid"):
                orders = []
                qty_ahead = 0
                for oid, qty in self.levels[side][ticks].items():
                    orders.append({"order_id": oid, "qty": qty})
                    if oid in ahead:
                        ahead[oid] = qty_ahead
                    qty_ahead += qty
                result[output_key].append({"price_ticks": ticks, "orders": orders})
        return result


def reconstruct(case):
    cutoff = case["decision_time_ns"]
    active = next((window for window in case["sessions"]
                   if window["open_ns"] <= cutoff < window["close_ns"]), None)
    if active is None:
        return unavailable("CLOSED")

    snapshot = None
    increments = {}
    for event in case["events"]:
        if event["recv_time_ns"] > cutoff:
            continue
        if event["kind"] == "snapshot":
            if event["session"] != active["session"]:
                continue
            if snapshot is None or event["through_seq"] > snapshot["through_seq"]:
                snapshot = event
        else:
            increments[event["seq"]] = event

    if snapshot is None:
        return unavailable("UNSYNCED")
    book = Book(snapshot["orders"])
    next_seq = snapshot["through_seq"] + 1
    for seq in sorted(increments):
        if seq < next_seq:
            continue
        if seq != next_seq:
            return unavailable("GAP", next_seq)
        book.apply(increments[seq])
        next_seq += 1
    return book.report(next_seq, case["probes"])
