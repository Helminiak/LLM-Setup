# violates: conflicting_duplicate
# A conflict check over all events runs before the horizon eligibility filter.
def _book(orders):
    levels = {"B": {}, "A": {}}
    for o in orders.values():
        side = o["side"]
        levels[side][o["price_tick"]] = levels[side].get(o["price_tick"], 0) + o["qty"]
    return levels


def solve(events, snapshots, decision_time_ns):
    pre_seen = {}
    for e in events:
        if not isinstance(e, dict):
            continue
        seq = e.get("seq")
        try:
            hash(seq)
        except TypeError:
            continue
        comparable = {k: v for k, v in e.items() if k != "recv_time_ns"}
        if seq in pre_seen:
            if pre_seen[seq] != comparable:
                return {"status": "abstain", "reason": "conflicting_duplicate"}
        else:
            pre_seen[seq] = comparable
    eligible = [e for e in events if isinstance(e, dict) and e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    if not eligible:
        return {"status": "abstain", "reason": "no_data", "last_seq": None, "duplicate_count": 0, "sessions": [], "bids": [], "asks": []}
    by_seq = {}
    seen = {}
    duplicate_count = 0
    has_non_integer_seq = False
    for e in eligible:
        seq = e.get("seq")
        comparable = {k: v for k, v in e.items() if k != "recv_time_ns"}
        try:
            hash(seq)
        except TypeError:
            # An unhashable seq can never form a same-seq group; treat it as non-integer and let the
            # post-scan check below abstain with invalid_transition.
            has_non_integer_seq = True
            continue
        if not isinstance(seq, int):
            # The duplicate/conflict pass runs over the whole eligible stream (including non-integer seqs)
            # before the non-integer-seq check, so conflicting_duplicate takes precedence regardless of order.
            has_non_integer_seq = True
        if seq in seen:
            prior = {k: v for k, v in seen[seq].items() if k != "recv_time_ns"}
            if prior != comparable:
                return {"status": "abstain", "reason": "conflicting_duplicate"}
            if isinstance(seq, int):
                duplicate_count += 1
        else:
            seen[seq] = e
            if isinstance(seq, int):
                by_seq[seq] = e
    if has_non_integer_seq:
        return {"status": "abstain", "reason": "invalid_transition"}
    ordered = [by_seq[s] for s in sorted(by_seq)]
    snap_by_seq = {s.get("snapshot_seq"): s for s in snapshots if isinstance(s, dict) and isinstance(s.get("snapshot_seq"), int)}
    orders = {}
    expected = None
    recovered = False
    sessions = set()

    def load_snapshot(s):
        nonlocal orders
        new_orders = {}
        for o in s.get("orders", []):
            if o.get("side") not in ("B", "A") or not isinstance(o.get("price_tick"), int) or not isinstance(o.get("qty"), int) or o["qty"] <= 0 or not isinstance(o.get("order_id"), str) or o["order_id"] in new_orders:
                return False
            new_orders[o["order_id"]] = {"side": o["side"], "price_tick": o["price_tick"], "qty": o["qty"]}
        orders = new_orders
        if isinstance(s.get("session_id"), str):
            sessions.add(s["session_id"])
        return True

    def apply(e):
        nonlocal orders
        if e.get("side") not in ("B", "A") or not isinstance(e.get("price_tick"), int) or not isinstance(e.get("qty"), int) or e["qty"] <= 0 or not isinstance(e.get("order_id"), str):
            return False
        oid = e["order_id"]
        kind = e.get("kind")
        if kind == "add":
            if oid in orders:
                return False
            orders[oid] = {"side": e["side"], "price_tick": e["price_tick"], "qty": e["qty"]}
        elif kind == "modify":
            if oid not in orders:
                return False
            orders[oid] = {"side": e["side"], "price_tick": e["price_tick"], "qty": e["qty"]}
        elif kind == "cancel":
            if oid not in orders:
                return False
            del orders[oid]
        else:
            return False
        if isinstance(e.get("session_id"), str):
            sessions.add(e["session_id"])
        return True

    for e in ordered:
        seq = e["seq"]
        if expected is None:
            expected = seq
        if seq > expected:
            snap = snap_by_seq.get(seq - 1)
            if snap is None or not load_snapshot(snap):
                return {"status": "abstain", "reason": "unrecovered_gap"}
            recovered = True
            expected = snap["snapshot_seq"] + 1
        if seq != expected or not apply(e):
            return {"status": "abstain", "reason": "invalid_transition"}
        expected += 1
    levels = _book(orders)
    return {"status": "recovered" if recovered else "complete", "last_seq": expected - 1, "duplicate_count": duplicate_count, "sessions": sorted(sessions), "bids": [[p, levels["B"][p]] for p in sorted(levels["B"])], "asks": [[p, levels["A"][p]] for p in sorted(levels["A"])]}
