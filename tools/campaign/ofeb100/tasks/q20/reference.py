def solve(events, snapshots, decision_time_ns, max_position_contracts, risk_budget_cents, tick_value_cents, commission_cents_per_contract_side, slippage_ticks, max_event_age_ns):
    eligible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", 10**30) <= decision_time_ns and e.get("event_time_ns", -10**30) >= decision_time_ns - max_event_age_ns]
    if not eligible:
        return {"status": "abstain", "reason": "no_data"}
    by = {}; dup = 0
    for e in eligible:
        if e["seq"] in by:
            if by[e["seq"]] != e: return {"status": "abstain", "reason": "conflicting_duplicate"}
            dup += 1
        else: by[e["seq"]] = e
    evs = sorted(by.values(), key=lambda e: e["seq"])
    snaps = {s["snapshot_seq"]: s for s in snapshots}
    st = {"pos": 0, "avg": 0, "stop": 0, "realized": 0, "comm": 0, "slip": 0, "auth": None, "target": 0, "remaining": 0, "seen": set(), "inhibited": False, "heartbeat": -10**30, "emergency_time": -10**30, "fills": 0}
    recovered = False
    first = evs[0]["seq"]
    def apply_snapshot(s):
        st.update({"pos": s["position_contracts"], "avg": s["average_entry_tick_floor"], "stop": s["stop_tick"], "realized": s["realized_cents"], "comm": s["commission_cents"], "slip": s["slippage_cents"], "auth": s.get("authorized_order_id"), "target": s.get("authorized_target_position_contracts", s["position_contracts"]), "remaining": s.get("authorized_remaining", 0), "inhibited": s.get("inhibited", False), "heartbeat": s.get("last_heartbeat_time_ns", -10**30)})
        st["seen"] = set(s.get("seen_fill_ids", []))
    if first != 1:
        if first - 1 not in snaps: return {"status": "abstain", "reason": "unrecovered_gap"}
        apply_snapshot(snaps[first - 1]); recovered = True
    sessions = set(); last = first - 1
    for e in evs:
        if e["seq"] != last + 1:
            if e["seq"] - 1 not in snaps: return {"status": "abstain", "reason": "unrecovered_gap"}
            apply_snapshot(snaps[e["seq"] - 1]); recovered = True
        last = e["seq"]; sessions.add(e["session_id"]); k = e["kind"]
        if k == "heartbeat":
            st["heartbeat"] = e["event_time_ns"]
        elif k == "control":
            if e["action"] == "emergency_stop":
                st["inhibited"] = True; st["emergency_time"] = e["event_time_ns"]
            elif e["action"] == "resume":
                if st["heartbeat"] <= st["emergency_time"]: return {"status": "abstain", "reason": "emergency_inhibition"}
                st["inhibited"] = False
            else: return {"status": "abstain", "reason": "stale_event"}
        elif k == "signal":
            target = e["target_position_contracts"]
            if abs(target) > max_position_contracts: return {"status": "abstain", "reason": "deterministic_limits"}
            if st["inhibited"] and target != 0: return {"status": "abstain", "reason": "emergency_inhibition"}
            if st["pos"] and target and (st["pos"] > 0) != (target > 0): return {"status": "abstain", "reason": "unintended_reversal"}
            if st["auth"] is not None and st["remaining"] > 0: return {"status": "abstain", "reason": "unauthorized_size_increase"}
            st.update({"auth": e["order_id"], "target": target, "remaining": abs(target - st["pos"]), "stop": e["stop_tick"]})
        elif k == "execution":
            state = e["state"]
            if state == "unknown": return {"status": "abstain", "reason": "unknown_order_state"}
            if state in ("cancelled", "rejected"):
                if e["order_id"] != st["auth"]: return {"status": "abstain", "reason": "unauthorized_size_increase"}
                st["auth"] = None; st["remaining"] = 0; continue
            if state != "filled": return {"status": "abstain", "reason": "unknown_order_state"}
            if st["inhibited"]: return {"status": "abstain", "reason": "emergency_inhibition"}
            if e["fill_id"] in st["seen"]: return {"status": "abstain", "reason": "duplicate_fill"}
            if e["order_id"] != st["auth"] or e["qty"] > st["remaining"]: return {"status": "abstain", "reason": "unauthorized_size_increase"}
            delta = e["qty"] if e["side"] == "buy" else -e["qty"]
            if (delta > 0 and st["target"] < st["pos"]) or (delta < 0 and st["target"] > st["pos"]): return {"status": "abstain", "reason": "unintended_reversal"}
            old = st["pos"]; new = old + delta
            if abs(new) > max_position_contracts or (old and new and (old > 0) != (new > 0)): return {"status": "abstain", "reason": "unintended_reversal"}
            if old == 0 or (old > 0) == (delta > 0):
                st["avg"] = (st["avg"] * abs(old) + e["price_tick"] * abs(delta)) // (abs(old) + abs(delta)) if new else 0
            else:
                direction = 1 if old > 0 else -1
                st["realized"] += direction * (e["price_tick"] - st["avg"]) * abs(delta) * tick_value_cents
                if new == 0: st["avg"] = 0
            st["pos"] = new; st["remaining"] -= e["qty"]; st["seen"].add(e["fill_id"]); st["fills"] += 1
            st["comm"] += commission_cents_per_contract_side * e["qty"]; st["slip"] += slippage_ticks * tick_value_cents * e["qty"]
            if st["remaining"] == 0: st["auth"] = None
        elif k == "stop_update":
            if st["pos"] == 0: return {"status": "abstain", "reason": "unauthorized_size_increase"}
            st["stop"] = e["stop_tick"]
        else:
            return {"status": "abstain", "reason": "stale_event"}
        if k in ("execution", "stop_update") and st["pos"]:
            direction = 1 if st["pos"] > 0 else -1
            risk = max(0, direction * (st["avg"] - st["stop"]) * abs(st["pos"]) * tick_value_cents) + (commission_cents_per_contract_side + slippage_ticks * tick_value_cents) * abs(st["pos"])
            if risk > risk_budget_cents: return {"status": "abstain", "reason": "risk_budget_violation"}
    direction = 1 if st["pos"] > 0 else -1 if st["pos"] < 0 else 0
    risk = max(0, direction * (st["avg"] - st["stop"]) * abs(st["pos"]) * tick_value_cents) + (commission_cents_per_contract_side + slippage_ticks * tick_value_cents) * abs(st["pos"]) if st["pos"] else 0
    unreal = direction * (0 - st["avg"]) * abs(st["pos"]) * tick_value_cents if False else 0
    net = st["realized"] - st["comm"] - st["slip"]
    disp = "inhibited" if st["inhibited"] else ("active" if st["pos"] else "flat")
    return {"status": "recovered" if recovered else "complete", "reason": "complete", "duplicate_count": dup, "last_seq": last, "session_count": len(sessions), "disposition": disp, "position_state": "inhibited" if st["inhibited"] else ("active" if st["pos"] else "flat"), "position_contracts": st["pos"], "target_position_contracts": st["target"], "authorized_order_id": st["auth"], "authorized_remaining": st["remaining"], "stop_tick": st["stop"], "average_entry_tick_floor": st["avg"], "realized_cents": st["realized"], "net_realized_cents": net, "commission_cents": st["comm"], "slippage_cents": st["slip"], "unrealized_gross_cents": unreal, "remaining_position_risk_cents": risk, "fill_count": st["fills"], "emergency_inhibited": st["inhibited"]}
