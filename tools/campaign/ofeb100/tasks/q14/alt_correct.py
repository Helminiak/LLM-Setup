def solve(events, snapshots, decision_time_ns, min_flow_contracts, max_adverse_ticks, min_exit_liquidity_contracts):
    data = [e for e in events if type(e.get("recv_time_ns")) is int
            and e["recv_time_ns"] <= decision_time_ns
            and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    if not data:
        return {"status": "abstain", "reason": "no_data", "disposition": "abstain"}
    uniq, dup, sessions = {}, 0, set()
    for e in data:
        if not isinstance(e.get("seq"), int) or isinstance(e.get("seq"), bool) or not isinstance(e.get("session_id"), str):
            return {"status": "abstain", "reason": "invalid_transition", "disposition": "abstain"}
        if e["seq"] in uniq:
            if uniq[e["seq"]] != e:
                return {"status": "abstain", "reason": "conflicting_duplicate", "disposition": "abstain"}
            dup += 1
        else:
            uniq[e["seq"]] = e
        sessions.add(e["session_id"])
    side = entry = None
    book = {"buy": {}, "sell": {}}
    flow = adverse = 0
    recovered = evidence = False
    first = None
    code = "none"
    last = None
    snaps = {s.get("snapshot_seq"): s for s in snapshots}

    def bad(reason):
        if first is not None and reason in ("unrecovered_gap", "unknown_flow_direction"):
            return result("breach_before_" + reason)
        return {"status": "abstain", "reason": reason, "disposition": "abstain"}

    def result(reason="complete"):
        liq = sum(book["buy" if side == "long" else "sell"].values())
        return {"status": "recovered" if recovered else "complete", "reason": reason,
                "disposition": "invalidate" if first is not None else "hold", "duplicate_count": dup,
                "last_seq": last, "session_count": len(sessions), "thesis_side": side, "entry_tick": entry,
                "net_flow_contracts": flow, "adverse_move_ticks": adverse, "exit_liquidity_contracts": liq,
                "invalidation_seq": first, "invalidation_code": code}

    def recover(s):
        nonlocal side, entry, book, flow, adverse, recovered, evidence
        if (not isinstance(s, dict) or not isinstance(s.get("session_id"), str) or s.get("thesis_side") not in ("long", "short")
                or not isinstance(s.get("entry_tick"), int) or not isinstance(s.get("net_flow_contracts"), int)
                or not isinstance(s.get("adverse_move_ticks"), int) or s["adverse_move_ticks"] < 0):
            return False
        new_book = {}
        for name, key in (("buy_levels", "buy"), ("sell_levels", "sell")):
            if not isinstance(s.get(name), list):
                return False
            new_book[key] = {}
            for level in s[name]:
                p, q = level.get("price_tick"), level.get("qty")
                if not isinstance(p, int) or isinstance(p, bool) or not isinstance(q, int) or isinstance(q, bool) or q < 0:
                    return False
                new_book[key][p] = new_book[key].get(p, 0) + q
        side, entry, book = s["thesis_side"], s["entry_tick"], new_book
        flow, adverse = s["net_flow_contracts"], s["adverse_move_ticks"]
        sessions.add(s["session_id"])
        recovered = evidence = True
        return True

    for e in sorted(uniq.values(), key=lambda x: x["seq"]):
        seq = e["seq"]
        if last is None and seq != 1:
            if not recover(snaps.get(seq - 1)):
                return bad("unrecovered_gap")
            last = seq - 1
        elif last is not None and seq != last + 1:
            if not recover(snaps.get(seq - 1)):
                return bad("unrecovered_gap")
            last = seq - 1
        kind = e.get("kind")
        if kind == "thesis_open":
            if side is not None or e.get("thesis_side") not in ("long", "short") or not isinstance(e.get("entry_tick"), int):
                return bad("invalid_transition")
            side, entry, book, flow, adverse = e["thesis_side"], e["entry_tick"], {"buy": {}, "sell": {}}, 0, 0
        elif kind in ("book_add", "book_cancel"):
            if side is None:
                return bad("no_thesis")
            if e.get("side") not in ("buy", "sell"):
                return bad("invalid_transition")
            p, q = e.get("price_tick"), e.get("qty")
            if not isinstance(p, int) or isinstance(p, bool) or not isinstance(q, int) or isinstance(q, bool) or q <= 0:
                return bad("invalid_transition")
            b = book[e["side"]]
            if kind == "book_cancel":
                if b.get(p, 0) < q:
                    return bad("invalid_transition")
                b[p] -= q
                if not b[p]:
                    del b[p]
            else:
                b[p] = b.get(p, 0) + q
            evidence = True
        elif kind == "trade":
            if side is None:
                return bad("no_thesis")
            if e.get("aggressor") not in ("buy", "sell", "unknown"):
                return bad("invalid_transition")
            p, q = e.get("price_tick"), e.get("qty")
            if not isinstance(p, int) or isinstance(p, bool) or not isinstance(q, int) or isinstance(q, bool) or q <= 0:
                return bad("invalid_transition")
            if e["aggressor"] == "unknown":
                return bad("unknown_flow_direction")
            supportive = (side == "long" and e["aggressor"] == "buy") or (side == "short" and e["aggressor"] == "sell")
            flow += q if supportive else -q
            adverse = max(adverse, max(0, entry - p if side == "long" else p - entry))
            evidence = True
        else:
            return bad("invalid_transition")
        if side is not None and evidence and first is None:
            liq = sum(book["buy" if side == "long" else "sell"].values())
            if flow <= -min_flow_contracts:
                first, code = seq, "adverse_flow"
            elif adverse >= max_adverse_ticks:
                first, code = seq, "adverse_price"
            elif liq < min_exit_liquidity_contracts:
                first, code = seq, "insufficient_liquidity"
        last = seq
    if side is None:
        return bad("no_thesis")
    return result()
