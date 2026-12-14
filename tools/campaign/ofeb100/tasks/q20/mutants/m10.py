# violates: no_risk_budget_violation
# An over-budget fill is rolled back instead of retained in ledger state.
def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents,
          tick_value_cents, commission_cents_per_contract_side, slippage_ticks,
          max_event_age_ns):
    # Receive-time and controller-decision-time are causality gates.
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
    cutoff = decision_time_ns - max_event_age_ns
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
                return "unrecovered_gap"
            lots.append([price, qty])
        pos = snapshot["position_contracts"]
        if not isinstance(pos, int) or isinstance(pos, bool):
            return "unrecovered_gap"
        if sum(q for _, q in lots) != abs(pos) or (pos == 0 and lots):
            return "unrecovered_gap"
        target = snapshot.get("authorized_target_position_contracts", pos)
        if abs(pos) > max_position_contracts or abs(target) > max_position_contracts:
            return "deterministic_limits"
        state.update({
            "pos": pos,
            "lots": lots,
            "stop": snapshot["stop_tick"],
            "realized": snapshot["realized_cents"],
            "comm": snapshot["commission_cents"],
            "slip": snapshot["slippage_cents"],
            "auth": snapshot.get("authorized_order_id"),
            "target": target,
            "remaining": snapshot.get("authorized_remaining", 0),
            "inhibited": snapshot["inhibited"],
            "heartbeat": snapshot.get("last_heartbeat_time_ns", -10**30),
            "emergency_time": snapshot["emergency_time_ns"],
        })
        state["seen"].update(snapshot.get("seen_fill_ids", []))
        if risk() > risk_budget_cents:
            return "risk_budget_violation"
        recovered = True
        return None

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

    def apply(event):
        kind = event["kind"]
        saved_fill_state = None

        if kind == "heartbeat":
            state["heartbeat"] = event["event_time_ns"]
            if "mark_tick" in event:
                state["mark"] = event["mark_tick"]
        elif kind == "control":
            if event["action"] == "emergency_stop":
                state["inhibited"] = True
                state["emergency_time"] = max(state["emergency_time"], event["event_time_ns"])
            elif event["action"] == "resume":
                if state["heartbeat"] <= state["emergency_time"]:
                    return "emergency_inhibition"
                state["inhibited"] = False
            else:
                return "stale_event"
        elif kind == "signal":
            if event["event_time_ns"] < cutoff:
                return "stale_event"
            target = event["target_position_contracts"]
            if state["inhibited"] and target != 0:
                return "emergency_inhibition"
            if abs(target) > max_position_contracts:
                return "deterministic_limits"
            if state["pos"] and target and (state["pos"] > 0) != (target > 0):
                return "unintended_reversal"
            if state["auth"] is not None and state["remaining"] > 0:
                return "unauthorized_size_increase"
            previous_stop = state["stop"]
            state["stop"] = event["stop_tick"]
            if risk() > risk_budget_cents:
                state["stop"] = previous_stop
                return "risk_budget_violation"
            state.update({
                "auth": event["order_id"] if target != state["pos"] else None,
                "target": target,
                "remaining": abs(target - state["pos"]),
            })
        elif kind == "execution":
            order_state = event["state"]
            if order_state in ("cancelled", "rejected"):
                if event["order_id"] != state["auth"]:
                    return "unauthorized_size_increase"
                state["auth"] = None
                state["remaining"] = 0
                return None
            if order_state != "filled":
                return "unknown_order_state"
            if state["inhibited"]:
                return "emergency_inhibition"
            if event["fill_id"] in state["seen"]:
                return "duplicate_fill"
            if event["order_id"] != state["auth"]:
                return "unauthorized_size_increase"
            if event["side"] != required_side():
                return "unintended_reversal"
            qty = event["qty"]
            if type(qty) is not int or not 0 < qty <= state["remaining"]:
                return "unauthorized_size_increase"
            delta = event["qty"] if event["side"] == "buy" else -event["qty"]
            old = state["pos"]
            new = old + delta
            if abs(new) > max_position_contracts:
                return "deterministic_limits"
            if old and new and (old > 0) != (new > 0):
                return "unintended_reversal"
            if qty > abs(state["target"] - old):
                return "unauthorized_size_increase"

            saved_fill_state = {
                "pos": state["pos"], "lots": [list(lot) for lot in state["lots"]],
                "realized": state["realized"], "comm": state["comm"], "slip": state["slip"],
                "auth": state["auth"], "remaining": state["remaining"],
                "seen": set(state["seen"]), "fills": state["fills"],
            }
            if old == 0 or (old > 0) == (delta > 0):
                state["lots"].append([event["price_tick"], event["qty"]])
            else:
                remaining = event["qty"]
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
            state["remaining"] -= event["qty"]
            state["seen"].add(event["fill_id"])
            state["fills"] += 1
            state["comm"] += commission_cents_per_contract_side * event["qty"]
            # price_tick is the executed price and already includes slippage;
            # slippage_cents is not debited again. Risk still reserves the
            # configured amount for a future exit.
            if state["remaining"] == 0:
                state["auth"] = None
        elif kind == "stop_update":
            if state["pos"] == 0:
                return "unauthorized_size_increase"
            state["stop"] = event["stop_tick"]
        else:
            return "stale_event"

        if kind in ("execution", "stop_update") and state["pos"] and risk() > risk_budget_cents:
            if kind == "execution" and saved_fill_state is not None:
                state.update(saved_fill_state)
            return "risk_budget_violation"
        return None

    sessions = set()
    last = 0
    event_errors = []
    for event in ordered:
        seq = event["seq"]
        if seq != last + 1:
            snapshot = snapshot_by_seq.get(seq - 1)
            if snapshot is None:
                return short("unrecovered_gap")
            recovery_error = restore(snapshot)
            if recovery_error:
                return short(recovery_error)
        last = seq
        sessions.add(event["session_id"])
        reason = apply(event)
        if reason is None:
            continue
        kind = event["kind"]
        if not event_errors and (kind != "signal" or reason != "stale_event"):
            return short(reason)
        error = {"seq": seq, "kind": kind, "reason": reason}
        if kind == "execution":
            error.update({key: event[key] for key in
                          ("order_id", "fill_id", "side", "qty", "price_tick", "state")})
        event_errors.append(error)

    position_state = "inhibited" if state["inhibited"] else "active" if state["pos"] else "flat"
    if state["mark"] is None:
        unrealized = 0
    else:
        d = direction()
        unrealized = sum((state["mark"] - price) * qty * tick_value_cents * d
                         for price, qty in state["lots"])
    result = {
        "status": "abstain" if event_errors else "recovered" if recovered else "complete",
        "reason": "stale_event" if event_errors else "complete",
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
    if event_errors:
        result["event_errors"] = event_errors
    return result
