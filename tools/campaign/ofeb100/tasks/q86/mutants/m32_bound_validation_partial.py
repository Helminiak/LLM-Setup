# violates: spec rule 1 conditions 4-6 require each bound integer and >= 0
def _is_int(v):
    return type(v) is int


def _invalid():
    return {
        "status": "invalid", "reason": "invalid",
        "admitted_count": 0, "rejected_count": 0,
        "earliest_canonical_ns": 0, "latest_canonical_ns": 0,
        "timeline": [], "systems": [], "events": [], "links": [],
    }


KINDS = ("submit", "ack", "fill", "cancel")


def _valid(packet):
    if not isinstance(packet, dict):
        return False
    for key in ("audit_at_ns", "max_offset_ns", "max_delay_ns", "max_age_ns",
                "systems", "events", "links"):
        if key not in packet:
            return False
    if not _is_int(packet["audit_at_ns"]) or packet["audit_at_ns"] < 0:
        return False
    v = packet["max_offset_ns"]
    if _is_int(v) and v < 0:
        return False
    v = packet["max_delay_ns"]
    if not _is_int(v):
        return False
    v = packet["max_age_ns"]
    if _is_int(v) and v < 0:
        return False
    audit_at = packet["audit_at_ns"]
    systems = packet["systems"]
    if not isinstance(systems, list):
        return False
    names = set()
    for entry in systems:
        if not isinstance(entry, list) or len(entry) != 2:
            return False
        name, samples = entry
        if not isinstance(name, str) or not name or name in names:
            return False
        names.add(name)
        if not isinstance(samples, list) or not samples:
            return False
        seqs = set()
        for sample in samples:
            if not isinstance(sample, list) or len(sample) != 5:
                return False
            seq, t1, t2, t3, t4 = sample
            if not _is_int(seq) or seq <= 0 or seq in seqs:
                return False
            seqs.add(seq)
            if not all(_is_int(v) for v in (t1, t2, t3, t4)):
                return False
            if t1 < 0 or t4 < 0:
                return False
            if t1 > t4 or t2 > t3:
                return False
            if t4 > audit_at:
                return False
    events = packet["events"]
    if not isinstance(events, list):
        return False
    ids = set()
    for ev in events:
        if not isinstance(ev, list) or len(ev) != 4:
            return False
        eid, system, local_ns, kind = ev
        if not _is_int(eid) or eid <= 0 or eid in ids:
            return False
        ids.add(eid)
        if not isinstance(system, str):
            return False
        if not _is_int(local_ns):
            return False
        if kind not in KINDS:
            return False
    links = packet["links"]
    if not isinstance(links, list):
        return False
    for link in links:
        if not isinstance(link, list) or len(link) != 2:
            return False
        a, b = link
        if not _is_int(a) or not _is_int(b) or a <= 0 or b <= 0:
            return False
        if a == b or a not in ids or b not in ids:
            return False
    return True


def audit(packet):
    if not _valid(packet):
        return _invalid()

    audit_at = packet["audit_at_ns"]
    max_offset = packet["max_offset_ns"]
    max_delay = packet["max_delay_ns"]
    max_age = packet["max_age_ns"]

    system_rows = []
    sync_info = {}
    for name, samples in sorted(packet["systems"], key=lambda e: e[0]):
        ordered = sorted(samples, key=lambda s: s[0])
        chosen = None
        first_fail = None
        for seq, t1, t2, t3, t4 in ordered:
            delay = (t4 - t1) - (t3 - t2)
            age = audit_at - t4
            if age > max_age:
                fail = "stale_sample"
            elif delay < 0:
                fail = "negative_delay"
            elif delay > max_delay:
                fail = "delay_exceeded"
            else:
                offset_num = (t2 - t1) + (t3 - t4)
                offset = offset_num // 2
                if abs(offset) > max_offset:
                    fail = "offset_exceeded"
                else:
                    fail = None
            if fail is None:
                chosen = (seq, offset, delay)
                break
            if first_fail is None:
                first_fail = fail
        if chosen is None:
            row = {
                "system": name, "sync_seq": 0, "offset_ns": 0, "delay_ns": 0,
                "sync_status": "unsynchronized", "reason": first_fail,
            }
            sync_info[name] = None
        else:
            seq, offset, delay = chosen
            row = {
                "system": name, "sync_seq": seq, "offset_ns": offset,
                "delay_ns": delay, "sync_status": "synchronized", "reason": "ok",
            }
            sync_info[name] = offset
        system_rows.append(row)

    events_sorted = sorted(packet["events"], key=lambda e: e[0])
    last_local = {}
    event_rows = []
    canonical = {}
    for eid, system, local_ns, kind in events_sorted:
        if system not in sync_info:
            disposition, reason, canon = "rejected", "unknown_system", 0
        elif sync_info[system] is None:
            disposition, reason, canon = "rejected", "unsynchronized", 0
        else:
            prev = last_local.get(system)
            if prev is not None and local_ns < prev:
                disposition, reason, canon = "rejected", "local_clock_regression", 0
            else:
                disposition, reason = "admitted", "ok"
                canon = local_ns - sync_info[system]
                canonical[eid] = canon
        if system in sync_info:
            last_local[system] = local_ns
        event_rows.append({
            "event_id": eid, "system": system, "canonical_ns": canon,
            "disposition": disposition, "reason": reason,
        })

    admitted = [row for row in event_rows if row["disposition"] == "admitted"]
    timeline = [row["event_id"] for row in sorted(
        admitted, key=lambda r: (r["canonical_ns"], r["event_id"]))]
    if admitted:
        earliest = min(r["canonical_ns"] for r in admitted)
        latest = max(r["canonical_ns"] for r in admitted)
    else:
        earliest, latest = 0, 0

    by_id = {row["event_id"]: row for row in event_rows}
    link_rows = []
    for a, b in sorted(packet["links"], key=lambda l: (l[0], l[1])):
        if by_id[a]["disposition"] != "admitted" or by_id[b]["disposition"] != "admitted":
            link_rows.append({"from": a, "to": b, "latency_ns": 0, "status": "unresolved"})
        else:
            latency = by_id[b]["canonical_ns"] - by_id[a]["canonical_ns"]
            link_rows.append({
                "from": a, "to": b, "latency_ns": latency,
                "status": "ok" if latency >= 0 else "causal_inversion",
            })

    return {
        "status": "audited", "reason": "ok",
        "admitted_count": len(admitted),
        "rejected_count": len(event_rows) - len(admitted),
        "earliest_canonical_ns": earliest, "latest_canonical_ns": latest,
        "timeline": timeline, "systems": system_rows,
        "events": event_rows, "links": link_rows,
    }
