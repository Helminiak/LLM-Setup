def _empty(status, reason, duplicate_count=0, last_seq=None, session_count=0):
    return {"status": status, "reason": reason, "duplicate_count": duplicate_count,
            "last_seq": last_seq, "session_count": session_count, "auction_count": 0,
            "failed_auction_count": 0, "balanced_auction_count": 0, "total_matched_qty": 0,
            "total_imbalance_qty": 0, "max_imbalance_qty": 0, "initiative_qty": 0,
            "responsive_qty": 0, "auctions": []}


def _levels(raw):
    out = {}
    for level in raw:
        price = level.get("price_tick")
        qty = level.get("qty")
        if not isinstance(price, int) or isinstance(price, bool) or not isinstance(qty, int) or isinstance(qty, bool) or qty < 0:
            return None
        out[price] = out.get(price, 0) + qty
    return out


def solve(events, snapshots, decision_time_ns, min_imbalance_qty):
    eligible = [e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns
                and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns]
    if not eligible:
        return _empty("abstain", "no_data")
    by_seq = {}
    duplicate_count = 0
    for e in eligible:
        seq = e.get("seq")
        if not isinstance(seq, int) or isinstance(seq, bool):
            return {"status": "abstain", "reason": "invalid_transition"}
        if seq in by_seq:
            if by_seq[seq] != e:
                return {"status": "abstain", "reason": "conflicting_duplicate"}
            duplicate_count += 1
        else:
            by_seq[seq] = e
    ordered = sorted(by_seq.values(), key=lambda e: e["seq"])
    snap_by_seq = {s.get("snapshot_seq"): s for s in snapshots}
    sessions = {e.get("session_id") for e in ordered}
    state = None
    last_seq = None
    recovered = False
    summaries = []

    def invalid():
        return {"status": "abstain", "reason": "invalid_transition"}

    for e in ordered:
        seq = e["seq"]
        if last_seq is not None and seq != last_seq + 1:
            snap = snap_by_seq.get(seq - 1)
            if snap is None or snap.get("auction_open") is not True or not isinstance(snap.get("reference_tick"), int):
                return {"status": "abstain", "reason": "unrecovered_gap"}
            buys = _levels(snap.get("buy_levels", []))
            sells = _levels(snap.get("sell_levels", []))
            if buys is None or sells is None:
                return invalid()
            state = {"reference_tick": snap["reference_tick"], "buy": buys, "sell": sells}
            sessions.add(snap.get("session_id"))
            last_seq = seq - 1
            recovered = True
        kind = e.get("kind")
        if kind == "auction_open":
            if state is not None or not isinstance(e.get("reference_tick"), int):
                return invalid()
            state = {"reference_tick": e["reference_tick"], "buy": {}, "sell": {}}
        elif kind in ("add", "cancel"):
            if state is None or e.get("side") not in ("buy", "sell"):
                return invalid()
            price, qty = e.get("price_tick"), e.get("qty")
            if not isinstance(price, int) or isinstance(price, bool) or not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
                return invalid()
            book = state[e["side"]]
            if kind == "cancel":
                if book.get(price, 0) < qty:
                    return invalid()
                book[price] -= qty
                if book[price] == 0:
                    del book[price]
            else:
                book[price] = book.get(price, 0) + qty
        elif kind == "execute":
            if state is None or e.get("aggressor") not in ("buy", "sell", "unknown"):
                return invalid()
            if not isinstance(e.get("price_tick"), int) or not isinstance(e.get("qty"), int) or e["qty"] <= 0:
                return invalid()
            if e["aggressor"] == "unknown":
                return {"status": "abstain", "reason": "ambiguous_aggressor"}
        elif kind == "auction_close":
            if state is None or not isinstance(e.get("matched_qty"), int) or e["matched_qty"] < 0:
                return invalid()
            buy_qty = sum(state["buy"].values())
            sell_qty = sum(state["sell"].values())
            ref = state["reference_tick"]
            initiative = sum(q for p, q in state["buy"].items() if p > ref)
            initiative += sum(q for p, q in state["sell"].items() if p < ref)
            responsive = buy_qty + sell_qty - initiative
            imbalance = abs(buy_qty - sell_qty)
            denom = max(buy_qty, sell_qty)
            balance = 1000000 if denom == 0 else (1000000 * min(buy_qty, sell_qty)) // denom
            summaries.append({"buy_qty": buy_qty, "sell_qty": sell_qty, "matched_qty": e["matched_qty"],
                              "balance_ppm": balance, "imbalance_qty": imbalance,
                              "initiative_qty": initiative, "responsive_qty": responsive,
                              "failed": e["matched_qty"] == 0 and imbalance >= min_imbalance_qty})
            state = None
        else:
            return invalid()
        sessions.add(e.get("session_id"))
        last_seq = seq
    if not summaries:
        out = _empty("recovered" if recovered else "complete", "no_closed_auction", duplicate_count, last_seq, len(sessions))
        return out
    failed = sum(1 for a in summaries if a["failed"])
    return {"status": "recovered" if recovered else "complete", "reason": "complete",
            "duplicate_count": duplicate_count, "last_seq": last_seq, "session_count": len(sessions),
            "auction_count": len(summaries), "failed_auction_count": failed,
            "balanced_auction_count": len(summaries) - failed,
            "total_matched_qty": sum(a["matched_qty"] for a in summaries),
            "total_imbalance_qty": sum(a["imbalance_qty"] for a in summaries),
            "max_imbalance_qty": max(a["imbalance_qty"] for a in summaries),
            "initiative_qty": sum(a["initiative_qty"] for a in summaries),
            "responsive_qty": sum(a["responsive_qty"] for a in summaries), "auctions": summaries}
