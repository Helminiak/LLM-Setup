"""Unit-price FIFO queue for the small synthetic contract counts."""
from collections import deque


def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents,
          tick_value_cents, commission_cents_per_contract_side, slippage_ticks,
          max_event_age_ns):
    visible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns
               and e.get("decision_time_ns", 10**30) <= decision_time_ns]
    if not visible:
        return {"status": "abstain", "reason": "no_data"}
    unique, duplicates = {}, 0
    for e in visible:
        if e["seq"] in unique:
            if unique[e["seq"]] != e:
                return {"status": "abstain", "reason": "conflicting_duplicate"}
            duplicates += 1
        else:
            unique[e["seq"]] = e
    evs = sorted(unique.values(), key=lambda e: e["seq"])
    snaps = {s["snapshot_seq"]: s for s in snapshots}
    st = {"p": 0, "lots": deque(), "stop": 0, "real": 0, "comm": 0, "slip": 0,
          "order": None, "target": 0, "left": 0, "seen": set(), "blocked": False,
          "hb": -10**30, "emergency": -10**30, "fills": 0, "mark": None}
    recovered = False

    def recover(s):
        nonlocal recovered
        lots = [[x["price_tick"], x["qty"]] for x in s["entry_lots"]]
        pos = s["position_contracts"]
        if (type(pos) is not int or any(type(p) is not int or type(q) is not int or q <= 0
                                        for p, q in lots)
                or sum(q for _, q in lots) != abs(pos)):
            return "unrecovered_gap"
        target = s.get("authorized_target_position_contracts", pos)
        if max(abs(pos), abs(target)) > max_position_contracts:
            return "deterministic_limits"
        st.update(p=pos, lots=deque(p for p, q in lots for _ in range(q)), stop=s["stop_tick"],
                  real=s["realized_cents"], comm=s["commission_cents"],
                  slip=s["slippage_cents"], order=s.get("authorized_order_id"),
                  target=target,
                  left=s.get("authorized_remaining", 0), blocked=s["inhibited"],
                  hb=s.get("last_heartbeat_time_ns", -10**30),
                  emergency=s["emergency_time_ns"])
        st["seen"] |= set(s.get("seen_fill_ids", []))
        if risk() > risk_budget_cents:
            return "risk_budget_violation"
        recovered = True

    def fail(reason):
        return {"status": "abstain", "reason": reason}

    def side():
        if st["p"] == 0:
            return "buy" if st["target"] > 0 else "sell" if st["target"] < 0 else None
        return "buy" if st["target"] > st["p"] else "sell" if st["target"] < st["p"] else None

    def risk(stop_tick=None):
        if not st["p"]:
            return 0
        d = 1 if st["p"] > 0 else -1
        stop_tick = st["stop"] if stop_tick is None else stop_tick
        stop = sum(max(0, d * (price - stop_tick)) for price in st["lots"])
        return stop * tick_value_cents + abs(st["p"]) * (commission_cents_per_contract_side + slippage_ticks * tick_value_cents)

    def handle(e):
        k = e["kind"]
        if k == "heartbeat":
            st["hb"] = e["event_time_ns"]
            if "mark_tick" in e:
                st["mark"] = e["mark_tick"]
        elif k == "control":
            if e["action"] == "emergency_stop":
                st["blocked"], st["emergency"] = True, max(st["emergency"], e["event_time_ns"])
            elif e["action"] == "resume":
                if st["hb"] <= st["emergency"]:
                    return "emergency_inhibition"
                st["blocked"] = False
            else:
                return "stale_event"
        elif k == "signal":
            if decision_time_ns - e["event_time_ns"] > max_event_age_ns:
                return "stale_event"
            t = e["target_position_contracts"]
            if st["blocked"] and t:
                return "emergency_inhibition"
            if abs(t) > max_position_contracts:
                return "deterministic_limits"
            if st["p"] and t and (st["p"] > 0) != (t > 0):
                return "unintended_reversal"
            if st["order"] is not None and st["left"]:
                return "unauthorized_size_increase"
            if risk(e["stop_tick"]) > risk_budget_cents:
                return "risk_budget_violation"
            st.update(order=e["order_id"] if t != st["p"] else None, target=t,
                      left=abs(t - st["p"]), stop=e["stop_tick"])
        elif k == "execution":
            if e["state"] in ("cancelled", "rejected"):
                if e["order_id"] != st["order"]:
                    return "unauthorized_size_increase"
                st["order"], st["left"] = None, 0
                return None
            if e["state"] != "filled":
                return "unknown_order_state"
            if st["blocked"]:
                return "emergency_inhibition"
            if e["fill_id"] in st["seen"]:
                return "duplicate_fill"
            if e["order_id"] != st["order"]:
                return "unauthorized_size_increase"
            if e["side"] != side():
                return "unintended_reversal"
            if type(e["qty"]) is not int or not 0 < e["qty"] <= st["left"]:
                return "unauthorized_size_increase"
            delta = e["qty"] if e["side"] == "buy" else -e["qty"]
            old, new = st["p"], st["p"] + delta
            if abs(new) > max_position_contracts:
                return "deterministic_limits"
            if old * new < 0:
                return "unintended_reversal"
            if e["qty"] > abs(st["target"] - old):
                return "unauthorized_size_increase"
            if old == 0 or (old > 0) == (delta > 0):
                st["lots"].extend([e["price_tick"]] * e["qty"])
            else:
                basis = sum(st["lots"].popleft() for _ in range(e["qty"]))
                proceeds = e["price_tick"] * e["qty"]
                st["real"] += (proceeds - basis) * tick_value_cents * (1 if old > 0 else -1)
            st["p"], st["left"] = new, st["left"] - e["qty"]
            st["seen"].add(e["fill_id"])
            st["fills"] += 1
            st["comm"] += e["qty"] * commission_cents_per_contract_side
            if not st["left"]:
                st["order"] = None
        elif k == "stop_update":
            if not st["p"]:
                return "unauthorized_size_increase"
            st["stop"] = e["stop_tick"]
        else:
            return "stale_event"
        if k in ("execution", "stop_update") and st["p"] and risk() > risk_budget_cents:
            return "risk_budget_violation"

    last = 0
    sessions = set()
    errors = []
    for e in evs:
        seq = e["seq"]
        if seq != last + 1:
            if seq - 1 not in snaps:
                return fail("unrecovered_gap")
            problem = recover(snaps[seq - 1])
            if problem:
                return fail(problem)
        last = seq
        sessions.add(e["session_id"])
        problem = handle(e)
        if not problem:
            continue
        if not errors and (e["kind"], problem) != ("signal", "stale_event"):
            return fail(problem)
        fields = ("seq", "kind")
        if e["kind"] == "execution":
            fields += ("order_id", "fill_id", "side", "qty", "price_tick", "state")
        errors.append(dict({field: e[field] for field in fields}, reason=problem))
    ps = "inhibited" if st["blocked"] else "active" if st["p"] else "flat"
    qty = len(st["lots"])
    basis = sum(st["lots"])
    avg = basis // qty if qty else 0
    unrealized = 0
    if st["mark"] is not None:
        unrealized = (st["mark"] * qty - basis) * tick_value_cents * (1 if st["p"] > 0 else -1)
    result = {"status": "recovered" if recovered else "complete", "reason": "complete",
            "duplicate_count": duplicates, "last_seq": last, "session_count": len(sessions),
            "disposition": ps, "position_state": ps, "position_contracts": st["p"],
            "target_position_contracts": st["target"], "authorized_order_id": st["order"],
            "authorized_remaining": st["left"], "stop_tick": st["stop"],
            "average_entry_tick_floor": avg, "realized_cents": st["real"],
            "net_realized_cents": st["real"] - st["comm"] - st["slip"],
            "commission_cents": st["comm"], "slippage_cents": st["slip"],
            "unrealized_gross_cents": unrealized,
            "remaining_position_risk_cents": risk(), "fill_count": st["fills"],
            "emergency_inhibited": st["blocked"]}
    if errors:
        result.update(status="abstain", reason="stale_event", event_errors=errors)
    return result
