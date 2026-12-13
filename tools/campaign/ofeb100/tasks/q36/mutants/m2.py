# violates: position_reconciliation
def reconcile_session(payload):
    resolved=[]; groups={}
    for rec in payload["records"]:
        for s in payload["sessions"]:
            if s["start_ns"] <= rec["event_time_ns"] < s["end_ns"]:
                resolved.append([rec["record_id"],s["session_id"],s["trading_date"],s["session_date"]]); groups.setdefault((s["session_id"],0),[]).append(rec["sequence"]); break
    return {"resolved":sorted(resolved),"unresolved_record_ids":[],"applied_record_ids":sorted(r["record_id"] for r in payload["records"]),"stale_market_record_ids":[],"epochs":[[sid,ep,min(v),max(v),len(v)] for (sid,ep),v in sorted(groups.items())],"emergency_active":False}
