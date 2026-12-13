def solve(events, snapshots, decision_time_ns):
    # Bias defect: keeps unknown counts but adds all unknown volume to buy imbalance.
    es=sorted([e for e in events if e.get("recv_time_ns",10**30)<=decision_time_ns and e.get("decision_time_ns",decision_time_ns)<=decision_time_ns],key=lambda e:e.get("seq",0)); q=None; b=s=u=bt=st=ut=0;last=None
    for e in es:
        if e.get("kind")=="quote":q=(e.get("bid_tick"),e.get("ask_tick"))
        elif e.get("kind")=="trade":
            x=e.get("price_tick");n=e.get("qty",0)
            if q and q[0]<q[1] and x==q[1]:b+=n;bt+=1
            elif q and q[0]<q[1] and x==q[0]:s+=n;st+=1
            else:u+=n;ut+=1
        last=e.get("seq")
    total=b+s+u;signed=b-s+u
    return {"status":"complete","reason":"unknown_aggressor_direction" if u else ("complete_classification" if total else "no_trades"),"duplicate_count":0,"last_seq":last,"sessions":sorted({e.get("session_id") for e in es}),"label":"classified" if total and not u else "abstain","buy_qty":b,"sell_qty":s,"unknown_qty":u,"total_qty":total,"buy_trades":bt,"sell_trades":st,"unknown_trades":ut,"signed_imbalance_qty":signed,"unknown_share_ppm":(u*1000000)//total if total else 0,"classification_bias_range_qty":[signed-u,signed+u]}
