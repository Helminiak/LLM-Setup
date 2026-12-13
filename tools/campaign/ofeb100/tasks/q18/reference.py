def solve(events, snapshots, decision_time_ns, latency_ns, mark_tick, tick_value_cents, commission_cents_per_contract_side, slippage_ticks):
    def same(a, b):
        return a == b

    eligible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", 10**30) <= decision_time_ns]
    if not eligible:
        return {"status": "abstain", "reason": "no_data"}
    byseq = {}
    dup = 0
    for e in eligible:
        s = e.get("seq")
        if s in byseq:
            if not same(byseq[s], e):
                return {"status": "abstain", "reason": "conflicting_duplicate"}
            dup += 1
        else:
            byseq[s] = e
    evs = sorted(byseq.values(), key=lambda x: x["seq"])
    snap_by_seq = {s.get("snapshot_seq"): s for s in snapshots}
    recovered = False
    first = evs[0]["seq"]
    state = {"bid": None, "ask": None, "bq": 0, "aq": 0, "active": [], "submitted": 0, "filled": 0, "fill_count": 0, "buy": 0, "sell": 0, "cash": 0, "comm": 0, "slip": 0, "queue": 0, "cancelled": 0}
    if first != 1:
        s = snap_by_seq.get(first - 1)
        if not s:
            return {"status": "abstain", "reason": "unrecovered_gap"}
        recovered = True
        state.update({"bid": s["bid_tick"], "ask": s["ask_tick"], "bq": s["bid_qty"], "aq": s["ask_qty"]})
        state["active"] = [{"order_id": o["order_id"], "side": o["side"], "price": o["price_tick"], "remaining": o["remaining"], "activation": -1} for o in s.get("active_orders", [])]
    pending = []
    seen_ids = {o["order_id"] for o in state["active"]}
    sessions = set()
    last = first - 1

    def activate(now):
        nonlocal pending
        ready = [x for x in pending if x["at"] <= now]
        pending = [x for x in pending if x["at"] > now]
        for x in ready:
            if x["kind"] == "submit":
                price = x["price"]
                if x["side"] == "buy":
                    ahead = state["bq"] if state["bid"] == price else 0
                else:
                    ahead = state["aq"] if state["ask"] == price else 0
                state["active"].append({"order_id": x["order_id"], "side": x["side"], "price": price, "remaining": x["qty"], "activation": x["seq"]})
            else:
                for o in state["active"]:
                    if o["order_id"] == x["order_id"]:
                        state["cancelled"] += o["remaining"]
                        o["remaining"] = 0
                        break
                state["active"] = [o for o in state["active"] if o["remaining"] > 0]

    for e in evs:
        if e["seq"] != last + 1:
            s = snap_by_seq.get(e["seq"] - 1)
            if not s:
                return {"status": "abstain", "reason": "unrecovered_gap"}
            recovered = True
            state.update({"bid": s["bid_tick"], "ask": s["ask_tick"], "bq": s["bid_qty"], "aq": s["ask_qty"]})
            state["active"] = [{"order_id": o["order_id"], "side": o["side"], "price": o["price_tick"], "remaining": o["remaining"], "activation": -1} for o in s.get("active_orders", [])]
            pending = []
        last = e["seq"]
        sessions.add(e["session_id"])
        activate(e["event_time_ns"])
        k = e["kind"]
        if k == "quote":
            if e["bid_tick"] > e["ask_tick"] or e["bid_qty"] < 0 or e["ask_qty"] < 0:
                return {"status": "abstain", "reason": "invalid_transition"}
            state.update({"bid": e["bid_tick"], "ask": e["ask_tick"], "bq": e["bid_qty"], "aq": e["ask_qty"]})
        elif k == "submit":
            if e["order_id"] in seen_ids or any(x.get("order_id") == e["order_id"] for x in pending) or e["side"] not in ("buy", "sell") or e["qty"] <= 0:
                return {"status": "abstain", "reason": "invalid_transition"}
            seen_ids.add(e["order_id"])
            state["submitted"] += e["qty"]
            pending.append({"kind": "submit", "at": e["event_time_ns"] + latency_ns, "order_id": e["order_id"], "side": e["side"], "price": e["price_tick"], "qty": e["qty"], "seq": e["seq"]})
            activate(e["event_time_ns"])
        elif k == "cancel":
            if not any(o["order_id"] == e["order_id"] for o in state["active"]) and not any(x.get("order_id") == e["order_id"] for x in pending):
                return {"status": "abstain", "reason": "invalid_transition"}
            pending.append({"kind": "cancel", "at": e["event_time_ns"] + latency_ns, "order_id": e["order_id"]})
            activate(e["event_time_ns"])
        elif k == "trade":
            if e["qty"] <= 0 or e["aggressor"] not in ("buy", "sell"):
                return {"status": "abstain", "reason": "invalid_transition"}
            side = "sell" if e["aggressor"] == "buy" else "buy"
            if side == "buy" and state["bid"] == e["price_tick"]:
                ahead = state["bq"]
                state["bq"] = max(0, state["bq"] - e["qty"])
            elif side == "sell" and state["ask"] == e["price_tick"]:
                ahead = state["aq"]
                state["aq"] = max(0, state["aq"] - e["qty"])
            else:
                ahead = 0
            rem = e["qty"]
            if ahead:
                used = min(ahead, rem)
                state["queue"] += used
                rem -= used
            for o in state["active"]:
                if rem <= 0:
                    break
                if o["side"] != side or o["price"] != e["price_tick"] or o["remaining"] <= 0:
                    continue
                if rem:
                    q = min(o["remaining"], rem)
                    o["remaining"] -= q
                    rem -= q
                    state["filled"] += q
                    state["fill_count"] += 1
                    if side == "buy": state["buy"] += q
                    else: state["sell"] += q
                    state["cash"] += (-1 if side == "buy" else 1) * e["price_tick"] * q * tick_value_cents
                    state["comm"] += commission_cents_per_contract_side * q
                    state["slip"] += slippage_ticks * tick_value_cents * q
            state["active"] = [o for o in state["active"] if o["remaining"] > 0]
        else:
            return {"status": "abstain", "reason": "invalid_transition"}
    activate(10**30)
    remaining = sum(o["remaining"] for o in state["active"]) + sum(x["qty"] for x in pending if x["kind"] == "submit")
    pos = state["buy"] - state["sell"]
    mark = pos * mark_tick * tick_value_cents
    gross = state["cash"] + mark
    net = gross - state["comm"] - state["slip"]
    return {"status": "recovered" if recovered else "complete", "reason": "complete", "duplicate_count": dup, "last_seq": last, "session_count": len(sessions), "submitted_contracts": state["submitted"], "filled_contracts": state["filled"], "fill_count": state["fill_count"], "remaining_contracts": remaining, "cancelled_contracts": state["cancelled"], "buy_filled_contracts": state["buy"], "sell_filled_contracts": state["sell"], "position_contracts": pos, "queue_wait_contracts": state["queue"], "gross_cashflow_cents": state["cash"], "commission_cents": state["comm"], "slippage_cents": state["slip"], "gross_mark_value_cents": mark, "gross_pnl_cents": gross, "net_pnl_cents": net, "net_expectancy_cents_per_submitted_contract": net // state["submitted"] if state["submitted"] else 0}
