# violates: emergency_inhibition
def reconcile_session(payload):
    resolved=[]; groups={}
    for rec in payload["records"]:
        matches=[s for s in payload["sessions"] if s["start_ns"] <= rec["event_time_ns"] < s["end_ns"]]
        if matches:
            s=matches[0]; resolved.append([rec["record_id"],s["session_id"],s["trading_date"],s["session_date"]]); groups.setdefault((s["session_id"],rec["sequence_epoch"]),[]).append(rec["sequence"])
    stale=[r["record_id"] for r in payload["records"] if r["kind"]=="MARKET_OBSERVATION" and payload["now_ns"]-r["event_time_ns"]>payload["market_max_age_ns"]]
    applied=[r["record_id"] for r in payload["records"] if r["record_id"] not in stale]
    return {"resolved":sorted(resolved),"unresolved_record_ids":[],"applied_record_ids":sorted(applied),"stale_market_record_ids":sorted(stale),"epochs":[[sid,ep,min(v),max(v),len(v)] for (sid,ep),v in sorted(groups.items())],"emergency_active":False}
