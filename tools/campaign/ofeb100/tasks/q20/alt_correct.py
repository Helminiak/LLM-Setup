def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents,
          tick_value_cents, commission_cents_per_contract_side, slippage_ticks,
          max_event_age_ns):
    visible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns
               and e.get("decision_time_ns", 10**30) <= decision_time_ns]
    if not visible:
        return {"status": "abstain", "reason": "no_data"}
    # Only signal records are market observations.  Old fills and controls
    # remain authoritative and are deliberately retained.
    if any(e.get("kind") == "signal"
           and e.get("event_time_ns", -10**30) < decision_time_ns - max_event_age_ns
           for e in visible):
        return {"status": "abstain", "reason": "stale_event"}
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
    st = {"p": 0, "lots": [], "stop": 0, "real": 0, "comm": 0, "slip": 0,
          "order": None, "target": 0, "left": 0, "seen": set(), "blocked": False,
          "hb": -10**30, "emergency": -10**30, "fills": 0, "mark": None}
    recovered = False

    def recover(s):
        nonlocal recovered
        lots = [[x["price_tick"], x["qty"]] for x in s["entry_lots"]]
        if sum(q for _, q in lots) != abs(s["position_contracts"]):
            return False
        st.update(p=s["position_contracts"], lots=lots, stop=s["stop_tick"],
                  real=s["realized_cents"], comm=s["commission_cents"],
                  slip=s["slippage_cents"], order=s.get("authorized_order_id"),
                  target=s.get("authorized_target_position_contracts", s["position_contracts"]),
                  left=s.get("authorized_remaining", 0), blocked=s["inhibited"],
                  hb=s.get("last_heartbeat_time_ns", -10**30),
                  emergency=s["emergency_time_ns"])
        st["seen"] = set(s.get("seen_fill_ids", []))
        recovered = True
        return True

    def fail(reason):
        return {"status": "abstain", "reason": reason}

    def side():
        if st["p"] == 0:
            return "buy" if st["target"] > 0 else "sell" if st["target"] < 0 else None
        return "buy" if st["target"] > st["p"] else "sell" if st["target"] < st["p"] else None

    def risk():
        if not st["p"]:
            return 0
        d = 1 if st["p"] > 0 else -1
        stop = sum(max(0, d * (price - st["stop"])) * qty for price, qty in st["lots"])
        return stop * tick_value_cents + abs(st["p"]) * (commission_cents_per_contract_side + slippage_ticks * tick_value_cents)

    first = evs[0]["seq"]
    if first != 1 and (first - 1 not in snaps or not recover(snaps[first - 1])):
        return fail("unrecovered_gap")
    last = first - 1
    sessions = set()
    for e in evs:
        if e["seq"] != last + 1:
            if e["seq"] - 1 not in snaps or not recover(snaps[e["seq"] - 1]):
                return fail("unrecovered_gap")
        last = e["seq"]
        sessions.add(e["session_id"])
        k = e["kind"]
        if k == "heartbeat":
            st["hb"] = e["event_time_ns"]
            if "mark_tick" in e:
                st["mark"] = e["mark_tick"]
        elif k == "control":
            if e["action"] == "emergency_stop":
                st["blocked"], st["emergency"] = True, e["event_time_ns"]
            elif e["action"] == "resume":
                if st["hb"] <= st["emergency"]:
                    return fail("emergency_inhibition")
                st["blocked"] = False
            else:
                return fail("stale_event")
        elif k == "signal":
            t = e["target_position_contracts"]
            if st["blocked"] and t:
                return fail("emergency_inhibition")
            if abs(t) > max_position_contracts:
                return fail("deterministic_limits")
            if st["p"] and t and (st["p"] > 0) != (t > 0):
                return fail("unintended_reversal")
            if st["order"] is not None and st["left"]:
                return fail("unauthorized_size_increase")
            st.update(order=e["order_id"] if t != st["p"] else None, target=t,
                      left=abs(t - st["p"]), stop=e["stop_tick"])
        elif k == "execution":
            if e["state"] == "unknown":
                return fail("unknown_order_state")
            if e["state"] in ("cancelled", "rejected"):
                if e["order_id"] != st["order"]:
                    return fail("unauthorized_size_increase")
                st["order"], st["left"] = None, 0
                continue
            if e["state"] != "filled":
                return fail("unknown_order_state")
            if st["blocked"]:
                return fail("emergency_inhibition")
            if e["fill_id"] in st["seen"]:
                return fail("duplicate_fill")
            if e["order_id"] != st["order"]:
                return fail("unauthorized_size_increase")
            if e["side"] != side():
                return fail("unintended_reversal")
            fill_qty = e.get("qty")
            if type(fill_qty) is not int or not 0 < fill_qty <= st["left"]:
                return fail("unauthorized_size_increase")
            delta = fill_qty if e["side"] == "buy" else -fill_qty
            old, new = st["p"], st["p"] + delta
            if abs(new) > max_position_contracts or (old and new and (old > 0) != (new > 0)):
                return fail("unintended_reversal")
            if old == 0 or (old > 0) == (delta > 0):
                st["lots"].append([e["price_tick"], fill_qty])
            else:
                n, d = fill_qty, 1 if old > 0 else -1
                while n:
                    price, qty = st["lots"][0]
                    take = min(n, qty)
                    st["real"] += d * (e["price_tick"] - price) * take * tick_value_cents
                    n -= take
                    if take == qty:
                        st["lots"].pop(0)
                    else:
                        st["lots"][0][1] -= take
            st["p"], st["left"] = new, st["left"] - fill_qty
            st["seen"].add(e["fill_id"]); st["fills"] += 1
            st["comm"] += fill_qty * commission_cents_per_contract_side
            if not st["left"]:
                st["order"] = None
        elif k == "stop_update":
            if not st["p"]:
                return fail("unauthorized_size_increase")
            st["stop"] = e["stop_tick"]
        else:
            return fail("stale_event")
        if k in ("execution", "stop_update") and st["p"] and risk() > risk_budget_cents:
            return fail("risk_budget_violation")
    ps = "inhibited" if st["blocked"] else "active" if st["p"] else "flat"
    qty = sum(q for _, q in st["lots"])
    avg = sum(p * q for p, q in st["lots"]) // qty if qty else 0
    if st["mark"] is None:
        unrealized = 0
    else:
        d = 1 if st["p"] > 0 else -1 if st["p"] < 0 else 0
        unrealized = sum((st["mark"] - p) * q * tick_value_cents * d
                         for p, q in st["lots"])
    return {"status": "recovered" if recovered else "complete", "reason": "complete",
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
