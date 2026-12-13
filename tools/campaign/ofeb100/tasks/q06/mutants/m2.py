def solve(events, snapshots, side, start_price_tick, decision_time_ns, min_sweep_levels, min_sweep_qty, min_cancel_qty):
    # Execution-accounting defect: treats an explicit cancellation as target execution.
    es = sorted([e for e in events if e.get("recv_time_ns", 10**30) <= decision_time_ns and e.get("decision_time_ns", decision_time_ns) <= decision_time_ns], key=lambda e: e.get("seq", 0))
    book = {}; trades = 0; cancels = 0; consumed = set(); last = None
    for e in es:
        s,p,q=e.get("side"),e.get("price_tick"),e.get("qty",0)
        if e.get("kind")=="quote": book[(s,p)]=q
        elif e.get("kind") in ("trade","cancel"):
            before=book.get((s,p),0); book[(s,p)]=max(0,before-q)
            if s==side and e.get("kind") in ("trade","cancel") and (e.get("kind")=="cancel" or e.get("aggressor")==("buy" if side=="A" else "sell")):
                trades += q
                if book[(s,p)]==0: consumed.add(p)
            if e.get("kind")=="cancel" and s==side: cancels += q
        last=e.get("seq")
    direction=1 if side=="A" else -1; levels=[]
    for i in range(min_sweep_levels):
        p=start_price_tick+direction*i
        if p in consumed: levels.append(p)
        else: break
    sweep=len(levels)>=min_sweep_levels and trades>=min_sweep_qty
    label="sweep" if sweep else ("cancellation" if cancels>=min_cancel_qty and trades==0 else ("ordinary_execution" if trades and not cancels else "abstain"))
    return {"status":"complete","reason":"consecutive_levels_consumed" if sweep else ("explicit_cancellation" if label=="cancellation" else ("single_level_execution" if label=="ordinary_execution" else "insufficient_evidence")),"duplicate_count":0,"last_seq":last,"sessions":sorted({e.get("session_id") for e in es}),"label":label,"target_trade_qty":trades,"cancel_qty":cancels,"levels_consumed":len(consumed),"sweep_levels":sorted(levels),"remaining_qty_at_start":book.get((side,start_price_tick),0)}
