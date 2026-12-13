def reconcile_session(payload):
    by_id = {}
    unresolved = []
    groups = {}
    for rec in payload["records"]:
        matches = [s for s in payload["sessions"] if s["start_ns"] <= rec["event_time_ns"] < s["end_ns"]]
        if len(matches) != 1:
            unresolved.append(rec["record_id"])
            continue
        session = matches[0]
        by_id[rec["record_id"]] = [rec["record_id"], session["session_id"], session["trading_date"], session["session_date"]]
        groups.setdefault((session["session_id"], rec["sequence_epoch"]), []).append(rec["sequence"])

    stale = []
    applied = []
    for rec in payload["records"]:
        old_market = (rec["kind"] == "MARKET_OBSERVATION"
                      and payload["now_ns"] - rec["event_time_ns"] > payload["market_max_age_ns"])
        (stale if old_market else applied).append(rec["record_id"])
    latest = False
    for rec in sorted(payload["records"], key=lambda r: (r["recv_time_ns"], r["record_id"])):
        if rec["kind"] == "EMERGENCY_CONTROL":
            latest = True
        elif rec["kind"] == "EMERGENCY_RELEASE":
            latest = False
    epochs = [[sid, epoch, min(values), max(values), len(values)]
              for (sid, epoch), values in sorted(groups.items())]
    return {
        "resolved": [by_id[k] for k in sorted(by_id)],
        "unresolved_record_ids": sorted(unresolved),
        "applied_record_ids": sorted(applied),
        "stale_market_record_ids": sorted(stale),
        "epochs": epochs,
        "emergency_active": latest,
    }
