TICK_CENTS = {"outright": 1250, "calendar_spread": 250}


def _blank(code):
    return {
        "status": code,
        "assigned": [],
        "pit_total_ticks": 0,
        "claimed_total_ticks": 0,
        "lookahead_count": 0,
        "discrepancy_ticks": 0,
        "discrepancy_cents": 0,
        "pit_total_cents": 0,
        "claimed_total_cents": 0,
    }


def _structure_bad(records, revisions, decisions):
    seen_records = set()
    for rid, event_time, _ in records:
        if rid <= 0 or event_time < 0 or rid in seen_records:
            return True
        seen_records.add(rid)
    seen_revs = set()
    publications = set()
    for rev_id, rid, _, published_at in revisions:
        if rev_id <= 0 or rid <= 0 or published_at < 0 or rev_id in seen_revs:
            return True
        if (rid, published_at) in publications:
            return True
        seen_revs.add(rev_id)
        publications.add((rid, published_at))
    seen_dec = set()
    for decision_id, t, rid, _ in decisions:
        if decision_id <= 0 or rid <= 0 or t < 0 or decision_id in seen_dec:
            return True
        seen_dec.add(decision_id)
    return False


def reconstruct(packet):
    records = packet["records"]
    revisions = packet["revisions"]
    decisions = packet["decisions"]

    if _structure_bad(records, revisions, decisions):
        return _blank("invalid")

    rate = TICK_CENTS.get(packet["leg"])
    if rate is None:
        return _blank("unknown_leg")

    record_ids = {row[0] for row in records}
    if any(row[1] not in record_ids for row in revisions):
        return _blank("unknown_record")
    if any(row[2] not in record_ids for row in decisions):
        return _blank("unknown_record")

    record_rows = {rid: (event_time, original) for rid, event_time, original in records}
    rev_rows = {}
    for rev_id, rid, revised_ticks, published_at in revisions:
        rev_rows.setdefault(rid, []).append((published_at, revised_ticks))

    out = []
    pit_sum = 0
    claim_sum = 0
    lookaheads = 0
    has_lookahead = False
    has_mismatch = False

    for decision_id, t, rid, claimed in decisions:
        event_time, original = record_rows[rid]
        history = rev_rows.get(rid, [])
        if event_time > t:
            pit_value = 0
            flag = "lookahead"
        else:
            applicable = sorted(
                (pub, val) for pub, val in history if pub <= t
            )
            pit_value = applicable[-1][1] if applicable else original
            if claimed == pit_value:
                flag = "ok"
            else:
                later = {val for pub, val in history if pub > t}
                earlier = {val for _, val in applicable}
                if claimed in later:
                    flag = "lookahead"
                elif claimed in earlier:
                    flag = "stale"
                else:
                    flag = "wrong"
        out.append([decision_id, pit_value, flag])
        pit_sum += pit_value
        claim_sum += claimed
        if flag == "lookahead":
            lookaheads += 1
            has_lookahead = True
        elif flag != "ok":
            has_mismatch = True

    out.sort(key=lambda row: row[0])
    if has_lookahead:
        status = "lookahead"
    elif has_mismatch:
        status = "value_mismatch"
    else:
        status = "ok"

    return {
        "status": status,
        "assigned": out,
        "pit_total_ticks": pit_sum,
        "claimed_total_ticks": claim_sum,
        "lookahead_count": lookaheads,
        "discrepancy_ticks": claim_sum - pit_sum,
        "discrepancy_cents": (claim_sum - pit_sum) * rate,
        "pit_total_cents": pit_sum * rate,
        "claimed_total_cents": claim_sum * rate,
    }
