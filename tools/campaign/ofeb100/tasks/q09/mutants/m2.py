"""Defect: treat adjacent populated rows in a sparse histogram as adjacent price ticks"""


def rejection(status):
    return {"status": status, "profile": None}


def volume_profile(case):
    start = case["start_ns"]
    end = case["end_ns"]
    decision = case["decision_time_ns"]
    session = next(
        (s for s in case["sessions"] if s["open_ns"] <= start and end <= s["close_ns"]),
        None,
    )
    if session is None:
        return rejection("SESSION_BOUNDARY")

    records = [
        record for record in case["events"]
        if record["session_id"] == session["session_id"] and record["recv_time_ns"] <= decision
    ]
    markers = {
        (record["kind"], record["event_time_ns"]): record["through_seq"]
        for record in records if record["kind"] in ("anchor", "seal")
    }
    anchor = markers.get(("anchor", start))
    seal = markers.get(("seal", end))
    if anchor is None:
        return rejection("MISSING_ANCHOR")
    if seal is None:
        return rejection("UNSEALED")

    increments = {
        record["seq"]: record for record in records
        if record["kind"] in ("trade", "correct") and anchor < record["seq"] <= seal
    }
    if seal < anchor or len(increments) != seal - anchor:
        return rejection("SEQUENCE_GAP")
    if any(not start <= record["event_time_ns"] < end for record in increments.values()):
        return rejection("SEQUENCE_GAP")

    trades = {}
    for seq in sorted(increments):
        record = increments[seq]
        trade_id = record["trade_id"]
        if record["kind"] == "trade" or trade_id in trades:
            trades[trade_id] = (record["price_ticks"], record["qty"])

    volumes = {}
    for price, quantity in trades.values():
        if quantity:
            volumes[price] = volumes.get(price, 0) + quantity
    if not volumes:
        return rejection("EMPTY")

    ticks = sorted(volumes)
    vpoc = min(ticks, key=lambda tick: (-volumes[tick], tick))
    total = sum(volumes.values())
    high_nodes = []
    low_nodes = []
    for below, tick, above in zip(ticks, ticks[1:], ticks[2:]):
        qty = volumes[tick]
        if qty > max(volumes[below], volumes[above]):
            high_nodes.append(tick)
        if qty < min(volumes[below], volumes[above]):
            low_nodes.append(tick)

    left_index = right_index = ticks.index(vpoc)
    included = volumes[vpoc]
    while 10000 * included < case["value_area_bps"] * total:
        left_qty = volumes[ticks[left_index - 1]] if left_index else -1
        right_qty = volumes[ticks[right_index + 1]] if right_index + 1 < len(ticks) else -1
        if left_qty >= right_qty:
            left_index -= 1
            included += left_qty
        else:
            right_index += 1
            included += right_qty
    left, right = ticks[left_index], ticks[right_index]

    return {
        "status": "OK",
        "profile": {
            "bins": [[tick, volumes[tick]] for tick in ticks],
            "total_qty": total,
            "vpoc_tick": vpoc,
            "hvn_ticks": high_nodes,
            "lvn_ticks": low_nodes,
            "value_area": [left, right, included],
        },
    }
