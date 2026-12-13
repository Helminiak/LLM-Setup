def solve(events, snapshots, decision_time_ns, min_imbalance_qty):
    # Activity defect: reverses the price-relative initiative rule.
    es = sorted([e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns], key=lambda e: e.get("seq", 0))
    opened = False; ref = 0; book = {"buy": {}, "sell": {}}; out = []
    for e in es:
        if e.get("kind") == "auction_open": opened = True; ref = e.get("reference_tick"); book = {"buy": {}, "sell": {}}
        elif e.get("kind") == "add" and opened: book[e.get("side")][e.get("price_tick")] = book[e.get("side")].get(e.get("price_tick"), 0) + e.get("qty", 0)
        elif e.get("kind") == "cancel" and opened: book[e.get("side")][e.get("price_tick")] -= e.get("qty", 0)
        elif e.get("kind") == "auction_close" and opened:
            b = sum(book["buy"].values()); s = sum(book["sell"].values()); ini = sum(q for p,q in book["buy"].items() if p < ref) + sum(q for p,q in book["sell"].items() if p > ref); im=abs(b-s)
            out.append({"buy_qty":b,"sell_qty":s,"matched_qty":e.get("matched_qty"),"balance_ppm":(1000000*min(b,s))//max(b,s) if max(b,s) else 1000000,"imbalance_qty":im,"initiative_qty":ini,"responsive_qty":b+s-ini,"failed":e.get("matched_qty")==0 and im>=min_imbalance_qty}); opened=False
    return {"status":"complete","reason":"complete","initiative_qty":sum(a["initiative_qty"] for a in out),"responsive_qty":sum(a["responsive_qty"] for a in out),"auctions":out}
