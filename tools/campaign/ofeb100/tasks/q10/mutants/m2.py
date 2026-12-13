def solve(events, snapshots, decision_time_ns, min_imbalance_qty):
    # Threshold defect: treats every zero-match imbalance as failed, even below the owner threshold.
    es = sorted([e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns], key=lambda e: e.get("seq", 0))
    opened = False; b = s = 0; out = []
    for e in es:
        if e.get("kind") == "auction_open": opened = True; b = s = 0
        elif e.get("kind") == "add" and opened:
            if e.get("side") == "buy": b += e.get("qty", 0)
            else: s += e.get("qty", 0)
        elif e.get("kind") == "auction_close" and opened:
            im = abs(b-s); out.append({"buy_qty": b, "sell_qty": s, "matched_qty": e.get("matched_qty", 0), "balance_ppm": (1000000 * min(b,s)) // max(b,s) if max(b,s) else 1000000, "imbalance_qty": im, "initiative_qty": b+s, "responsive_qty": 0, "failed": e.get("matched_qty", 0) == 0 and im > 0}); opened = False
    return {"status": "complete", "reason": "complete", "failed_auction_count": sum(1 for a in out if a["failed"]), "balanced_auction_count": sum(1 for a in out if not a["failed"]), "auctions": out}
