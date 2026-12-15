# violates: lookahead_rejection
def reconstruct(packet):
    def early(code):
        return {"status": code, "assigned": [], "pit_total_ticks": 0,
                "claimed_total_ticks": 0, "lookahead_count": 0,
                "discrepancy_ticks": 0, "discrepancy_cents": 0,
                "pit_total_cents": 0, "claimed_total_cents": 0}

    records = packet["records"]
    revisions = packet["revisions"]
    decisions = packet["decisions"]

    rec_map = {}
    for rid, event_time, original in records:
        if rid <= 0 or event_time < 0 or rid in rec_map:
            return early("invalid")
        rec_map[rid] = (event_time, original)

    rev_ids = set()
    seen_pub = set()
    for rev_id, rid, revised_ticks, published_at in revisions:
        if rev_id <= 0 or rid <= 0 or published_at < 0 or rev_id in rev_ids:
            return early("invalid")
        if (rid, published_at) in seen_pub:
            return early("invalid")
        rev_ids.add(rev_id)
        seen_pub.add((rid, published_at))

    dec_ids = set()
    for decision_id, t, rid, claimed_ticks in decisions:
        if decision_id <= 0 or rid <= 0 or t < 0 or decision_id in dec_ids:
            return early("invalid")
        dec_ids.add(decision_id)

    leg = packet["leg"]
    if leg == "outright":
        tick_cents = 1250
    elif leg == "calendar_spread":
        tick_cents = 250
    else:
        return early("unknown_leg")

    for rev_id, rid, revised_ticks, published_at in revisions:
        if rid not in rec_map:
            return early("unknown_record")
    for decision_id, t, rid, claimed_ticks in decisions:
        if rid not in rec_map:
            return early("unknown_record")

    by_record = {}
    for rev_id, rid, revised_ticks, published_at in revisions:
        by_record.setdefault(rid, []).append((published_at, revised_ticks))

    assigned = []
    pit_total = 0
    claimed_total = 0
    lookahead_count = 0
    any_lookahead = False
    any_mismatch = False
    for decision_id, t, rid, claimed_ticks in decisions:
        event_time, original = rec_map[rid]
        if event_time > t:
            history = by_record.get(rid, [])
            known = [(pub, val) for pub, val in history if pub <= t]
            pit = max(known, key=lambda row: row[0])[1] if known else 0
            verdict = "lookahead"
        else:
            history = by_record.get(rid, [])
            known = [(pub, val) for pub, val in history if pub <= t]
            if known:
                pit = max(known, key=lambda row: row[0])[1]
            else:
                pit = original
            if claimed_ticks == pit:
                verdict = "ok"
            else:
                future_vals = {val for pub, val in history if pub > t}
                known_vals = {val for pub, val in known}
                if claimed_ticks in future_vals:
                    verdict = "lookahead"
                elif claimed_ticks in known_vals:
                    verdict = "stale"
                else:
                    verdict = "wrong"
        assigned.append([decision_id, pit, verdict])
        pit_total += pit
        claimed_total += claimed_ticks
        if verdict == "lookahead":
            lookahead_count += 1
            any_lookahead = True
        elif verdict != "ok":
            any_mismatch = True

    assigned.sort(key=lambda row: row[0])
    if any_lookahead:
        status = "lookahead"
    elif any_mismatch:
        status = "value_mismatch"
    else:
        status = "ok"
    return {"status": status,
            "assigned": assigned,
            "pit_total_ticks": pit_total,
            "claimed_total_ticks": claimed_total,
            "lookahead_count": lookahead_count,
            "discrepancy_ticks": claimed_total - pit_total,
            "discrepancy_cents": (claimed_total - pit_total) * tick_cents,
            "pit_total_cents": pit_total * tick_cents,
            "claimed_total_cents": claimed_total * tick_cents}
