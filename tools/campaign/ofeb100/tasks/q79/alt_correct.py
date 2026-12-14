RATES = {"outright": 1250, "calendar_spread": 250}


def _empty(code):
    return {"status": code, "assessments": [], "survivors": [], "pairs": [],
            "excluded_count": 0, "admissible_features": 0, "tested_predictions": 0,
            "move_cents": 0, "position_pnl_cents": 0}


def _malformed(packet):
    if packet["contracts"] <= 0 or packet["as_of"] < 0:
        return True
    seen = set()
    for fid, _, at in packet["observations"]:
        if fid <= 0 or at < 0 or fid in seen:
            return True
        seen.add(fid)
    explanations = packet["explanations"]
    if not explanations:
        return True
    seen_exp = set()
    for eid, preds in explanations:
        if eid <= 0 or eid in seen_exp:
            return True
        seen_exp.add(eid)
        seen_pred = set()
        for fid, _ in preds:
            if fid <= 0 or fid in seen_pred:
                return True
            seen_pred.add(fid)
    return False


def assess(packet):
    if _malformed(packet):
        return _empty("invalid")
    rate = RATES.get(packet["leg"])
    if rate is None:
        return _empty("unknown_leg")

    live = {fid: val for fid, val, at in packet["observations"] if at <= packet["as_of"]}

    rows = []
    surviving = []
    tested_total = 0
    excluded = 0
    for eid, preds in packet["explanations"]:
        bad = []
        tested = 0
        good = 0
        for fid, value in preds:
            if fid not in live:
                continue
            tested += 1
            if live[fid] == value:
                good += 1
            else:
                bad.append((fid, value, live[fid]))
        tested_total += tested
        if bad:
            excluded += 1
            first = sorted(bad)[0]
            rows.append([eid, "excluded", first[0], first[1], first[2]])
        else:
            surviving.append((eid, good))
            rows.append([eid, "consistent", 0, 0, 0])

    rows.sort(key=lambda r: r[0])
    ids = sorted(eid for eid, _ in surviving)
    pairs = [[ids[a], ids[b]] for a in range(len(ids)) for b in range(a + 1, len(ids))]

    if len(ids) == 0:
        status = "all_excluded"
    elif len(ids) > 1:
        status = "indistinguishable"
    else:
        only = [good for eid, good in surviving if eid == ids[0]][0]
        status = "identified" if only > 0 else "unconfirmed"

    cents = packet["move_ticks"] * rate
    return {"status": status, "assessments": rows, "survivors": ids, "pairs": pairs,
            "excluded_count": excluded, "admissible_features": len(live),
            "tested_predictions": tested_total, "move_cents": cents,
            "position_pnl_cents": cents * packet["contracts"]}
