def solve(events, snapshots, decision_time_ns, min_imbalance_qty):
    # Lookahead defect: admits the late close and orders by event time instead of receive/seq.
    es = sorted(events, key=lambda e: e.get("event_time_ns", 0))
    opened = False
    buys = sells = 0
    ref = 0
    summaries = []
    for e in es:
        k = e.get("kind")
        if k == "auction_open":
            opened = True; ref = e.get("reference_tick", 0); buys = sells = 0
        elif k == "add" and opened:
            if e.get("side") == "buy": buys += e.get("qty", 0)
            else: sells += e.get("qty", 0)
        elif k == "auction_close" and opened:
            im = abs(buys - sells)
            summaries.append({"buy_qty": buys, "sell_qty": sells, "matched_qty": e.get("matched_qty", 0), "balance_ppm": (1000000 * min(buys, sells)) // max(buys, sells) if max(buys, sells) else 1000000, "imbalance_qty": im, "initiative_qty": 0, "responsive_qty": buys + sells, "failed": e.get("matched_qty", 0) == 0 and im >= min_imbalance_qty})
            opened = False
    if not summaries:
        return {"status": "complete", "reason": "no_closed_auction", "auction_count": 0, "last_seq": None}
    return {"status": "complete", "reason": "complete", "auction_count": len(summaries), "failed_auction_count": sum(a["failed"] for a in summaries), "auctions": summaries}
