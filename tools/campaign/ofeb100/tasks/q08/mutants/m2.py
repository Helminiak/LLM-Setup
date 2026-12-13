def solve(events, snapshots, decision_time_ns):
    # Direction defect: assigns every non-ask trade to sell, including inside and locked touches.
    es=sorted([e for e in events if e.get("recv_time_ns",10**30)<=decision_time_ns and e.get("decision_time_ns",decision_time_ns)<=decision_time_ns],key=lambda e:e.get("seq",0)); q=None; b=s=0;bt=st=0;last=None
    for e in es:
        if e.get("kind")=="quote": q=(e.get("bid_tick"),e.get("ask_tick"))
        elif e.get("kind")=="trade":
            x=e.get("price_tick"); n=e.get("qty",0)
            if q and q[0]<q[1] and x==q[1]:b+=n;bt+=1
            else:s+=n;st+=1
        last=e.get("seq")
    total=b+s; signed=b-s
    return {"status":"complete","reason":"complete_classification","duplicate_count":0,"last_seq":last,"sessions":sorted({e.get("session_id") for e in es}),"label":"classified","buy_qty":b,"sell_qty":s,"unknown_qty":0,"total_qty":total,"buy_trades":bt,"sell_trades":st,"unknown_trades":0,"signed_imbalance_qty":signed,"unknown_share_ppm":0,"classification_bias_range_qty":[signed,signed]}
