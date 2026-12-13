def _session(sessions, start, end):
    for item in sessions:
        if item.get("open_ns") <= start and end <= item.get("close_ns"):
            return item.get("session_id")
    return None


def _result(status):
    return {"status": status, "profile": None}


def _body(event):
    return {key: value for key, value in event.items() if key != "recv_time_ns"}


def _certified(case, session, start, end, decision, anchor_seq, seal_seq):
    if seal_seq < anchor_seq:
        return None
    by_seq = {}
    for event in case.get("events", []):
        if event.get("session_id") != session or event.get("recv_time_ns") > decision:
            continue
        if event.get("kind") in ("anchor", "seal"):
            continue
        seq = event.get("seq")
        if not isinstance(seq, int) or seq < anchor_seq + 1 or seq > seal_seq:
            continue
        if not (start <= event.get("event_time_ns") < end):
            return None
        old = by_seq.get(seq)
        if old is not None and _body(old) != _body(event):
            return None
        by_seq[seq] = event
    if any(seq not in by_seq for seq in range(anchor_seq + 1, seal_seq + 1)):
        return None
    ordered = [by_seq[seq] for seq in range(anchor_seq + 1, seal_seq + 1)]
    last_time = None
    for event in ordered:
        event_time = event.get("event_time_ns")
        if last_time is not None and event_time < last_time:
            return None
        last_time = event_time
    return ordered


def volume_profile(case):
    start = case["start_ns"]
    end = case["end_ns"]
    decision = case["decision_time_ns"]
    session = _session(case.get("sessions", []), start, end)
    if session is None:
        return _result("SESSION_BOUNDARY")

    eligible = [
        event for event in case.get("events", [])
        if event.get("session_id") == session and event.get("recv_time_ns") <= decision
    ]
    anchors = [
        event for event in eligible
        if event.get("kind") == "anchor" and event.get("event_time_ns") == start
    ]
    if not anchors:
        return _result("MISSING_ANCHOR")
    seals = [
        event for event in eligible
        if event.get("kind") == "seal" and event.get("event_time_ns") == end
    ]
    if not seals:
        return _result("UNSEALED")
    anchor_seq = anchors[0].get("through_seq")
    seal_seq = seals[0].get("through_seq")
    if not isinstance(anchor_seq, int) or not isinstance(seal_seq, int):
        return _result("SEQUENCE_GAP")
    ordered = _certified(case, session, start, end, decision, anchor_seq, seal_seq)
    if ordered is None:
        return _result("SEQUENCE_GAP")

    trades = {}
    corrections = []
    for event in ordered:
        if event.get("kind") == "trade":
            trades[event.get("trade_id")] = event
        elif event.get("kind") == "correct":
            corrections.append(event)
    final_price = {trade_id: event.get("price_ticks") for trade_id, event in trades.items()}
    final_qty = {trade_id: event.get("qty") for trade_id, event in trades.items()}
    trade_seq = {trade_id: event.get("seq") for trade_id, event in trades.items()}
    for event in corrections:
        trade_id = event.get("trade_id")
        if trade_id in trades and trade_seq[trade_id] < event.get("seq"):
            final_price[trade_id] = event.get("price_ticks")
            final_qty[trade_id] = event.get("qty")

    volumes = {}
    for trade_id in trades:
        qty = final_qty[trade_id]
        if qty > 0:
            price = final_price[trade_id]
            volumes[price] = volumes.get(price, 0) + qty
    if not volumes:
        return _result("EMPTY")

    lo = min(volumes)
    hi = max(volumes)
    ticks = {tick: volumes.get(tick, 0) for tick in range(lo, hi + 1)}
    bins = [[tick, ticks[tick]] for tick in sorted(volumes)]
    total = sum(volumes.values())
    vpoc = min(volumes, key=lambda tick: (-volumes[tick], tick))
    hvn = []
    lvn = []
    for tick in range(lo + 1, hi):
        if ticks[tick] <= 0:
            continue
        if ticks[tick] > ticks[tick - 1] and ticks[tick] > ticks[tick + 1]:
            hvn.append(tick)
        if ticks[tick] < ticks[tick - 1] and ticks[tick] < ticks[tick + 1]:
            lvn.append(tick)

    lower = vpoc
    upper = vpoc
    included = ticks[vpoc]
    target_bps = case["value_area_bps"]
    while 10000 * included < target_bps * total:
        left = lower - 1 if lower > lo else None
        right = upper + 1 if upper < hi else None
        if left is None:
            chosen = right
        elif right is None:
            chosen = left
        elif ticks[left] >= ticks[right]:
            chosen = left
        else:
            chosen = right
        if chosen == left:
            lower = left
        else:
            upper = right
        included += ticks[chosen]

    profile = {
        "bins": bins,
        "total_qty": total,
        "vpoc_tick": vpoc,
        "hvn_ticks": hvn,
        "lvn_ticks": lvn,
        "value_area": [lower, upper, included],
    }
    return {"status": "OK", "profile": profile}
