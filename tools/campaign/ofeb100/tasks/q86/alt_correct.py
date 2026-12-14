EVENT_KINDS = frozenset(("submit", "ack", "fill", "cancel"))


def _int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _bad_result():
    return {
        "status": "invalid", "reason": "invalid",
        "admitted_count": 0, "rejected_count": 0,
        "earliest_canonical_ns": 0, "latest_canonical_ns": 0,
        "timeline": [], "systems": [], "events": [], "links": [],
    }


def _check_packet(p):
    if type(p) is not dict:
        return False
    needed = ("audit_at_ns", "max_offset_ns", "max_delay_ns", "max_age_ns",
              "systems", "events", "links")
    if any(k not in p for k in needed):
        return False
    for k in needed[:4]:
        if not _int(p[k]) or p[k] < 0:
            return False
    if type(p["systems"]) is not list:
        return False
    names = []
    for sys_entry in p["systems"]:
        if type(sys_entry) is not list or len(sys_entry) != 2:
            return False
        nm, samples = sys_entry
        if type(nm) is not str or len(nm) == 0 or nm in names:
            return False
        names.append(nm)
        if type(samples) is not list or len(samples) == 0:
            return False
        seq_seen = []
        for s in samples:
            if type(s) is not list or len(s) != 5:
                return False
            seq, t1, t2, t3, t4 = s
            if not _int(seq) or seq < 1 or seq in seq_seen:
                return False
            seq_seen.append(seq)
            if any(not _int(z) for z in (t1, t2, t3, t4)):
                return False
            if t1 < 0 or t4 < 0 or t1 > t4 or t2 > t3 or t4 > p["audit_at_ns"]:
                return False
    if type(p["events"]) is not list:
        return False
    id_seen = []
    for e in p["events"]:
        if type(e) is not list or len(e) != 4:
            return False
        eid, sysname, local, kind = e
        if not _int(eid) or eid < 1 or eid in id_seen:
            return False
        id_seen.append(eid)
        if type(sysname) is not str or not _int(local) or kind not in EVENT_KINDS:
            return False
    if type(p["links"]) is not list:
        return False
    for lk in p["links"]:
        if type(lk) is not list or len(lk) != 2:
            return False
        u, v = lk
        if not _int(u) or not _int(v) or u < 1 or v < 1:
            return False
        if u == v or u not in id_seen or v not in id_seen:
            return False
    return True


def _sample_outcome(sample, audit_at, max_age, max_delay, max_offset):
    seq, t1, t2, t3, t4 = sample
    delay = (t4 - t1) - (t3 - t2)
    if audit_at - t4 > max_age:
        return ("stale_sample", None)
    if delay < 0:
        return ("negative_delay", None)
    if delay > max_delay:
        return ("delay_exceeded", None)
    numerator = (t2 - t1) + (t3 - t4)
    offset = numerator // 2
    if abs(offset) > max_offset:
        return ("offset_exceeded", None)
    return (None, (seq, offset, delay))


def audit(packet):
    if not _check_packet(packet):
        return _bad_result()
    at = packet["audit_at_ns"]
    max_age = packet["max_age_ns"]
    max_delay = packet["max_delay_ns"]
    max_offset = packet["max_offset_ns"]

    sys_names = sorted(entry[0] for entry in packet["systems"])
    sys_data = {}
    for entry in packet["systems"]:
        sys_data[entry[0]] = sorted(entry[1], key=lambda s: s[0])

    systems_out = []
    offsets = {}
    for nm in sys_names:
        failure = None
        accepted = None
        for sample in sys_data[nm]:
            why, ok = _sample_outcome(sample, at, max_age, max_delay, max_offset)
            if ok is not None:
                accepted = ok
                break
            if failure is None:
                failure = why
        if accepted is None:
            offsets[nm] = None
            systems_out.append({
                "system": nm, "sync_seq": 0, "offset_ns": 0, "delay_ns": 0,
                "sync_status": "unsynchronized", "reason": failure,
            })
        else:
            seq, offset, delay = accepted
            offsets[nm] = offset
            systems_out.append({
                "system": nm, "sync_seq": seq, "offset_ns": offset,
                "delay_ns": delay, "sync_status": "synchronized", "reason": "ok",
            })

    ordered_events = sorted(packet["events"], key=lambda x: x[0])
    seen_local = {}
    events_out = []
    canon_map = {}
    for eid, sysname, local, kind in ordered_events:
        if sysname not in offsets:
            disp, why, canon = "rejected", "unknown_system", 0
        elif offsets[sysname] is None:
            disp, why, canon = "rejected", "unsynchronized", 0
        else:
            prior = seen_local.get(sysname)
            if prior is not None and local < prior:
                disp, why, canon = "rejected", "local_clock_regression", 0
            else:
                disp, why = "admitted", "ok"
                canon = local - offsets[sysname]
                canon_map[eid] = canon
        if sysname in offsets:
            seen_local[sysname] = local
        events_out.append({
            "event_id": eid, "system": sysname, "canonical_ns": canon,
            "disposition": disp, "reason": why,
        })

    admitted_ids = [r["event_id"] for r in events_out if r["disposition"] == "admitted"]
    ordered_timeline = sorted(
        (r for r in events_out if r["disposition"] == "admitted"),
        key=lambda r: (r["canonical_ns"], r["event_id"]),
    )
    timeline = [r["event_id"] for r in ordered_timeline]
    if timeline:
        lo = ordered_timeline[0]["canonical_ns"]
        hi = ordered_timeline[-1]["canonical_ns"]
    else:
        lo = hi = 0

    state = {r["event_id"]: r for r in events_out}
    links_out = []
    for u, v in sorted(packet["links"], key=lambda x: (x[0], x[1])):
        if state[u]["disposition"] != "admitted" or state[v]["disposition"] != "admitted":
            links_out.append({"from": u, "to": v, "latency_ns": 0, "status": "unresolved"})
        else:
            delta = state[v]["canonical_ns"] - state[u]["canonical_ns"]
            links_out.append({
                "from": u, "to": v, "latency_ns": delta,
                "status": "ok" if delta >= 0 else "causal_inversion",
            })

    return {
        "status": "audited", "reason": "ok",
        "admitted_count": len(admitted_ids),
        "rejected_count": len(events_out) - len(admitted_ids),
        "earliest_canonical_ns": lo, "latest_canonical_ns": hi,
        "timeline": timeline, "systems": systems_out,
        "events": events_out, "links": links_out,
    }
