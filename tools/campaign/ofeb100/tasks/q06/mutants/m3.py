def solve(events, snapshots, side, start_price_tick, decision_time_ns, min_sweep_levels, min_sweep_qty, min_cancel_qty):
    # Sweep detector defect: counts any consumed target levels, ignoring adjacency and the start tick.
    es=sorted([e for e in events if e.get("recv_time_ns",10**30)<=decision_time_ns],key=lambda e:e.get("seq",0)); book={}; t=0; c=0; consumed=set(); last=None
    for e in es:
        s,p,q=e.get("side"),e.get("price_tick"),e.get("qty",0)
        if e.get("kind")=="quote": book[(s,p)]=q
        elif e.get("kind") in ("trade","cancel"):
            book[(s,p)]=max(0,book.get((s,p),0)-q)
            if e.get("kind")=="cancel" and s==side:c+=q
            if e.get("kind")=="trade" and s==side and e.get("aggressor")==("buy" if side=="A" else "sell"):
                t+=q
                if book[(s,p)]==0:consumed.add(p)
        last=e.get("seq")
    sweep=len(consumed)>=min_sweep_levels and t>=min_sweep_qty
    label="sweep" if sweep else ("cancellation" if c>=min_cancel_qty and t==0 else ("ordinary_execution" if t and not c else "abstain"))
    return {"status":"complete","reason":"consecutive_levels_consumed" if sweep else ("explicit_cancellation" if label=="cancellation" else ("single_level_execution" if label=="ordinary_execution" else "insufficient_evidence")),"duplicate_count":0,"last_seq":last,"sessions":sorted({e.get("session_id") for e in es}),"label":label,"target_trade_qty":t,"cancel_qty":c,"levels_consumed":len(consumed),"sweep_levels":sorted(consumed) if sweep else [],"remaining_qty_at_start":book.get((side,start_price_tick),0)}
