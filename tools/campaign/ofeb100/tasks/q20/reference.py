def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents,
          tick_value_cents, commission_cents_per_contract_side, slippage_ticks,
          max_event_age_ns):
    # Receive-time and controller-decision-time are causality gates. An event
    # which passes them but is too old is visible evidence of an unsafe gap;
    # it is not silently discarded.
    causal = [
        e for e in events
        if e.get("recv_time_ns", 10**30) <= decision_time_ns
        and e.get("decision_time_ns", 10**30) <= decision_time_ns
    ]
    if not causal:
        return {"status": "abstain", "reason": "no_data"}
    by_seq = {}
    duplicate_count = 0
    for event in causal:
        seq = event["seq"]
        if seq in by_seq:
            if by_seq[seq] != event:
                return {"status": "abstain", "reason": "conflicting_duplicate"}
            duplicate_count += 1
        else:
            by_seq[seq] = event
    ordered = sorted(by_seq.values(), key=lambda e: e["seq"])
    # Signals are the only market observations in this synthetic contract.
    # Execution reports and control events are authoritative and must never be
    # age-dropped: a trailing fill or emergency stop is still applied.
    cutoff = decision_time_ns - max_event_age_ns
    if any(e.get("kind") == "signal"
           and e.get("event_time_ns", -10**30) < cutoff for e in ordered):
        return {"status": "abstain", "reason": "stale_event"}
    snapshot_by_seq = {s["snapshot_seq"]: s for s in snapshots}
    state = {
        "pos": 0,
        # FIFO lots keep realization exact even when the weighted average is
        # non-integral. They are only an accounting representation; position
        # authorization remains aggregate and target-based.
        "lots": [],
        "stop": 0,
        "realized": 0,
        "comm": 0,
        "slip": 0,
        "auth": None,
        "target": 0,
        "remaining": 0,
        "seen": set(),
        "inhibited": False,
        "heartbeat": -10**30,
        "emergency_time": -10**30,
        "fills": 0,
        "mark": None,
    }
    recovered = False

    def restore(snapshot):
        nonlocal recovered
        lots = []
        for lot in snapshot["entry_lots"]:
            price = lot["price_tick"]
            qty = lot["qty"]
            if (not isinstance(price, int) or isinstance(price, bool)
                    or not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0):
                return False
            lots.append([price, qty])
        pos = snapshot["position_contracts"]
        if not isinstance(pos, int) or isinstance(pos, bool):
            return False
        if sum(q for _, q in lots) != abs(pos) or (pos == 0 and lots):
            return False
        state.update({
            "pos": pos,
            "lots": lots,
            "stop": snapshot["stop_tick"],
            "realized": snapshot["realized_cents"],
            "comm": snapshot["commission_cents"],
            "slip": snapshot["slippage_cents"],
            "auth": snapshot.get("authorized_order_id"),
            "target": snapshot.get("authorized_target_position_contracts", pos),
            "remaining": snapshot.get("authorized_remaining", 0),
            "inhibited": snapshot["inhibited"],
            "heartbeat": snapshot.get("last_heartbeat_time_ns", -10**30),
            "emergency_time": snapshot["emergency_time_ns"],
        })
        state["seen"] = set(snapshot.get("seen_fill_ids", []))
        recovered = True
        return True

    def direction():
        return 1 if state["pos"] > 0 else -1 if state["pos"] < 0 else 0

    def average_floor():
        qty = sum(q for _, q in state["lots"])
        return sum(price * q for price, q in state["lots"]) // qty if qty else 0

    def risk():
        if not state["pos"]:
            return 0
        d = direction()
        stop_ticks = sum(max(0, d * (price - state["stop"])) * qty
                         for price, qty in state["lots"])
        return (stop_ticks * tick_value_cents
                + (commission_cents_per_contract_side
                   + slippage_ticks * tick_value_cents) * abs(state["pos"]))

    def required_side():
        pos = state["pos"]
        target = state["target"]
        if pos == 0:
            return "buy" if target > 0 else "sell" if target < 0 else None
        if target > pos:
            return "buy"
        if target < pos:
            return "sell"
        return None

    def short(reason):
        return {"status": "abstain", "reason": reason}

    first = ordered[0]["seq"]
    if first != 1:
        snapshot = snapshot_by_seq.get(first - 1)
        if snapshot is None or not restore(snapshot):
            return short("unrecovered_gap")

    sessions = set()
    last = first - 1
    for event in ordered:
        seq = event["seq"]
        if seq != last + 1:
            snapshot = snapshot_by_seq.get(seq - 1)
            if snapshot is None or not restore(snapshot):
                return short("unrecovered_gap")
        last = seq
        sessions.add(event["session_id"])
        kind = event["kind"]

        if kind == "heartbeat":
            state["heartbeat"] = event["event_time_ns"]
            if "mark_tick" in event:
                state["mark"] = event["mark_tick"]
        elif kind == "control":
            if event["action"] == "emergency_stop":
                state["inhibited"] = True
                state["emergency_time"] = event["event_time_ns"]
            elif event["action"] == "resume":
                if state["heartbeat"] <= state["emergency_time"]:
                    return short("emergency_inhibition")
                state["inhibited"] = False
            else:
                return short("stale_event")
        elif kind == "signal":
            target = event["target_position_contracts"]
            if state["inhibited"] and target != 0:
                return short("emergency_inhibition")
            if abs(target) > max_position_contracts:
                return short("deterministic_limits")
            if state["pos"] and target and (state["pos"] > 0) != (target > 0):
                return short("unintended_reversal")
            if state["auth"] is not None and state["remaining"] > 0:
                return short("unauthorized_size_increase")
            state.update({
                "auth": event["order_id"] if target != state["pos"] else None,
                "target": target,
                "remaining": abs(target - state["pos"]),
                "stop": event["stop_tick"],
            })
        elif kind == "execution":
            order_state = event["state"]
            if order_state == "unknown":
                return short("unknown_order_state")
            if order_state in ("cancelled", "rejected"):
                if event["order_id"] != state["auth"]:
                    return short("unauthorized_size_increase")
                state["auth"] = None
                state["remaining"] = 0
                continue
            if order_state != "filled":
                return short("unknown_order_state")
            if state["inhibited"]:
                return short("emergency_inhibition")
            if event["fill_id"] in state["seen"]:
                return short("duplicate_fill")
            if event["order_id"] != state["auth"]:
                return short("unauthorized_size_increase")
            if event["side"] != required_side():
                return short("unintended_reversal")
            fill_qty = event.get("qty")
            if type(fill_qty) is not int or not 0 < fill_qty <= state["remaining"]:
                return short("unauthorized_size_increase")
            delta = fill_qty if event["side"] == "buy" else -fill_qty
            old = state["pos"]
            new = old + delta
            if abs(new) > max_position_contracts or (old and new and (old > 0) != (new > 0)):
                return short("unintended_reversal")

            if old == 0 or (old > 0) == (delta > 0):
                state["lots"].append([event["price_tick"], fill_qty])
            else:
                remaining = fill_qty
                d = 1 if old > 0 else -1
                while remaining:
                    price, qty = state["lots"][0]
                    take = min(remaining, qty)
                    state["realized"] += d * (event["price_tick"] - price) * take * tick_value_cents
                    remaining -= take
                    if take == qty:
                        state["lots"].pop(0)
                    else:
                        state["lots"][0][1] = qty - take
            state["pos"] = new
            state["remaining"] -= fill_qty
            state["seen"].add(event["fill_id"])
            state["fills"] += 1
            state["comm"] += commission_cents_per_contract_side * fill_qty
            # price_tick is the executed price and already includes slippage;
            # slippage_cents is not debited again. Risk still reserves the
            # configured amount for a future exit.
            if state["remaining"] == 0:
                state["auth"] = None
        elif kind == "stop_update":
            if state["pos"] == 0:
                return short("unauthorized_size_increase")
            state["stop"] = event["stop_tick"]
        else:
            return short("stale_event")

        if kind in ("execution", "stop_update") and state["pos"] and risk() > risk_budget_cents:
            return short("risk_budget_violation")

    position_state = "inhibited" if state["inhibited"] else "active" if state["pos"] else "flat"
    if state["mark"] is None:
        unrealized = 0
    else:
        d = direction()
        unrealized = sum((state["mark"] - price) * qty * tick_value_cents * d
                         for price, qty in state["lots"])
    return {
        "status": "recovered" if recovered else "complete",
        "reason": "complete",
        "duplicate_count": duplicate_count,
        "last_seq": last,
        "session_count": len(sessions),
        "disposition": position_state,
        "position_state": position_state,
        "position_contracts": state["pos"],
        "target_position_contracts": state["target"],
        "authorized_order_id": state["auth"],
        "authorized_remaining": state["remaining"],
        "stop_tick": state["stop"],
        "average_entry_tick_floor": average_floor(),
        "realized_cents": state["realized"],
        "net_realized_cents": state["realized"] - state["comm"] - state["slip"],
        "commission_cents": state["comm"],
        "slippage_cents": state["slip"],
        "unrealized_gross_cents": unrealized,
        "remaining_position_risk_cents": risk(),
        "fill_count": state["fills"],
        "emergency_inhibited": state["inhibited"],
    }
