# violates: emergency_inhibition
# Author-written regression probe.
def reconcile_session(payload):
    sessions = payload["sessions"]
    resolved = []
    unresolved = []
    groups = {}
    for rec in payload["records"]:
        matches = [s for s in sessions if s["start_ns"] <= rec["event_time_ns"] < s["end_ns"]]
        if len(matches) != 1:
            unresolved.append(rec["record_id"])
            continue
        session = matches[0]
        sid = session["session_id"]
        resolved.append([rec["record_id"], sid, session["trading_date"], session["session_date"]])
        groups.setdefault((sid, rec["sequence_epoch"]), []).append(rec["sequence"])

    applied = []
    stale = []
    for rec in payload["records"]:
        if rec["kind"] == "MARKET_OBSERVATION" and payload["now_ns"] - rec["event_time_ns"] > payload["market_max_age_ns"]:
            stale.append(rec["record_id"])
        else:
            applied.append(rec["record_id"])

    emergency_active = False
    unresolved_set = set(unresolved)
    controls = sorted((r for r in payload["records"] if r["kind"] in ("EMERGENCY_CONTROL", "EMERGENCY_RELEASE")
                       and r["record_id"] not in unresolved_set),
                      key=lambda r: (r["recv_time_ns"], r["record_id"]))
    for rec in controls:
        emergency_active = rec["kind"] == "EMERGENCY_CONTROL"

    epochs = []
    for (sid, epoch), sequences in sorted(groups.items()):
        epochs.append([sid, epoch, min(sequences), max(sequences), len(sequences)])
    return {
        "resolved": sorted(resolved),
        "unresolved_record_ids": sorted(unresolved),
        "applied_record_ids": sorted(applied),
        "stale_market_record_ids": sorted(stale),
        "epochs": epochs,
        "emergency_active": emergency_active,
    }
