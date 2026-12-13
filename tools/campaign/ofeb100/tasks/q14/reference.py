def _levels(raw):
    out = {}
    if not isinstance(raw, list):
        return None
    for level in raw:
        p, q = level.get("price_tick"), level.get("qty")
        if not isinstance(p, int) or isinstance(p, bool) or not isinstance(q, int) or isinstance(q, bool) or q < 0:
            return None
        out[p] = out.get(p, 0) + q
    return out


def _short(status, reason, disposition="abstain"):
    return {"status": status, "reason": reason, "disposition": disposition}


def solve(events, snapshots, decision_time_ns, min_flow_contracts, max_adverse_ticks, min_exit_liquidity_contracts):
    eligible = [e for e in events if type(e.get("recv_time_ns")) is int
                and e["recv_time_ns"] <= decision_time_ns
                and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    if not eligible:
        return _short("abstain", "no_data")
    by_seq = {}
    duplicate_count = 0
    sessions = set()
    for e in eligible:
        seq = e.get("seq")
        if not isinstance(seq, int) or isinstance(seq, bool) or not isinstance(e.get("session_id"), str):
            return _short("abstain", "invalid_transition")
        if seq in by_seq:
            if by_seq[seq] != e:
                return _short("abstain", "conflicting_duplicate")
            duplicate_count += 1
        else:
            by_seq[seq] = e
        sessions.add(e.get("session_id"))
    ordered = sorted(by_seq.values(), key=lambda e: e["seq"])
    snap_by_seq = {s.get("snapshot_seq"): s for s in snapshots}
    thesis = None
    buy, sell = {}, {}
    flow = 0
    adverse = 0
    recovered = False
    evidence = False
    invalidation_seq = None
    invalidation_code = "none"
    last_seq = None

    def result(reason="complete"):
        liquidity = sum((buy if thesis["side"] == "long" else sell).values())
        return {"status": "recovered" if recovered else "complete", "reason": reason,
                "disposition": "invalidate" if invalidation_seq is not None else "hold",
                "duplicate_count": duplicate_count, "last_seq": last_seq, "session_count": len(sessions),
                "thesis_side": thesis["side"], "entry_tick": thesis["entry"], "net_flow_contracts": flow,
                "adverse_move_ticks": adverse, "exit_liquidity_contracts": liquidity,
                "invalidation_seq": invalidation_seq, "invalidation_code": invalidation_code}

    def bad(reason):
        if invalidation_seq is not None and reason in ("unrecovered_gap", "unknown_flow_direction"):
            return result("breach_before_" + reason)
        return _short("abstain", reason)

    def restore(snap):
        nonlocal thesis, buy, sell, flow, adverse, recovered, evidence
        if not isinstance(snap.get("session_id"), str) or snap.get("thesis_side") not in ("long", "short"):
            return False
        if not isinstance(snap.get("entry_tick"), int) or not isinstance(snap.get("net_flow_contracts"), int):
            return False
        if not isinstance(snap.get("adverse_move_ticks"), int) or snap["adverse_move_ticks"] < 0:
            return False
        b, s = _levels(snap.get("buy_levels")), _levels(snap.get("sell_levels"))
        if b is None or s is None:
            return False
        thesis = {"side": snap["thesis_side"], "entry": snap["entry_tick"]}
        buy, sell, flow, adverse = b, s, snap["net_flow_contracts"], snap["adverse_move_ticks"]
        sessions.add(snap["session_id"])
        recovered = True
        evidence = True
        return True

    for e in ordered:
        seq = e["seq"]
        if last_seq is None:
            if seq != 1:
                snap = snap_by_seq.get(seq - 1)
                if snap is None or not restore(snap):
                    return bad("unrecovered_gap")
                last_seq = seq - 1
        elif seq != last_seq + 1:
            snap = snap_by_seq.get(seq - 1)
            if snap is None or not restore(snap):
                return bad("unrecovered_gap")
            last_seq = seq - 1
        kind = e.get("kind")
        if kind == "thesis_open":
            if thesis is not None or e.get("thesis_side") not in ("long", "short") or not isinstance(e.get("entry_tick"), int):
                return bad("invalid_transition")
            thesis = {"side": e["thesis_side"], "entry": e["entry_tick"]}
            buy, sell, flow, adverse = {}, {}, 0, 0
        elif kind in ("book_add", "book_cancel"):
            if thesis is None:
                return bad("no_thesis")
            if e.get("side") not in ("buy", "sell"):
                return bad("invalid_transition")
            p, q = e.get("price_tick"), e.get("qty")
            if not isinstance(p, int) or isinstance(p, bool) or not isinstance(q, int) or isinstance(q, bool) or q <= 0:
                return bad("invalid_transition")
            book = buy if e["side"] == "buy" else sell
            if kind == "book_cancel":
                if book.get(p, 0) < q:
                    return bad("invalid_transition")
                book[p] -= q
                if book[p] == 0:
                    del book[p]
            else:
                book[p] = book.get(p, 0) + q
            evidence = True
        elif kind == "trade":
            if thesis is None:
                return bad("no_thesis")
            if e.get("aggressor") not in ("buy", "sell", "unknown"):
                return bad("invalid_transition")
            p, q = e.get("price_tick"), e.get("qty")
            if not isinstance(p, int) or isinstance(p, bool) or not isinstance(q, int) or isinstance(q, bool) or q <= 0:
                return bad("invalid_transition")
            if e["aggressor"] == "unknown":
                return bad("unknown_flow_direction")
            supportive = (thesis["side"] == "long" and e["aggressor"] == "buy") or (thesis["side"] == "short" and e["aggressor"] == "sell")
            flow += q if supportive else -q
            move = thesis["entry"] - p if thesis["side"] == "long" else p - thesis["entry"]
            adverse = max(adverse, max(0, move))
            evidence = True
        else:
            return bad("invalid_transition")
        if thesis is not None and evidence and invalidation_seq is None:
            liquidity = sum((buy if thesis["side"] == "long" else sell).values())
            code = None
            if flow <= -min_flow_contracts:
                code = "adverse_flow"
            elif adverse >= max_adverse_ticks:
                code = "adverse_price"
            elif liquidity < min_exit_liquidity_contracts:
                code = "insufficient_liquidity"
            if code is not None:
                invalidation_seq, invalidation_code = seq, code
        last_seq = seq
    if thesis is None:
        return bad("no_thesis")
    return result()
