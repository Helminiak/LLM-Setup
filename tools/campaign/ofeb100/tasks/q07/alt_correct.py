"""Replay revisions into a ledger, then evaluate the two extreme allocations."""
from itertools import groupby


def divergence(case):
    def answer(reason, label="ABSTAIN", metrics=None):
        return dict(reason=reason, label=label, metrics=metrics)

    a, b, c, d = (case[k] for k in
                  ("window_start_ns", "split_ns", "window_end_ns", "decision_time_ns"))
    for s in case["sessions"]:
        if s["open_ns"] <= a and d < s["close_ns"]:
            break
    else:
        return answer("session_boundary")

    markers, records = {}, {}
    for e in case["events"]:
        t = e["event_time_ns"]
        if e["session"] == s["session"] and e["recv_time_ns"] <= d and a <= t <= c:
            if "seq" in e:
                records[e["seq"]] = e
            else:
                markers[e["kind"], t] = e
    left = markers.get(("anchor", a))
    right = markers.get(("seal", c))
    if left is None:
        return answer("missing_anchor")
    if right is None:
        return answer("unsealed_window")
    lo, hi = left["through_seq"], right["through_seq"]
    keys = sorted(k for k in records if lo < k <= hi)
    if hi - lo != len(keys):
        return answer("sequence_gap")

    states = [left["regime"], None]
    prices, ledger = {}, {}
    stream = (records[k] for k in keys)
    for t, group in groupby(stream, key=lambda x: x["event_time_ns"]):
        side = int(t >= b)
        if side and states[1] is None:
            states[1] = states[0]
        state = states[side]
        for e in group:
            kind = e["kind"]
            if kind == "auction":
                state = e["regime"]
            elif kind == "mark":
                prices[t] = e["price_ticks"]
            elif kind == "trade":
                ledger[e["trade_id"]] = [side, e["aggressor"], e["qty"]]
            elif kind == "correct":
                ledger[e["trade_id"]][2] = e["qty"]
        if t not in (a, b) and states[side] != state:
            return answer("unstable_auction")
        states[side] = state
    if "transition" in states:
        return answer("unstable_auction")
    if b not in prices or c not in prices:
        return answer("missing_boundary_mark")

    limits = case["thresholds"][states[1]]
    volume = [0, 0]
    bounds = [[0, 0], [0, 0]]
    for i, direction, size in ledger.values():
        volume[i] += size
        bounds[i][0] += size if direction == "buy" else -size
        bounds[i][1] += -size if direction == "sell" else size
    if any(v < limits["min_volume"] for v in volume):
        return answer("insufficient_volume")
    denom = volume[0] * volume[1]
    shift = [bounds[1][j]*volume[0] - bounds[0][1-j]*volume[1] for j in (0, 1)]
    move = prices[c] - prices[b]
    metrics = dict(prior_regime=states[0], current_regime=states[1],
                   prior_volume=volume[0], current_volume=volume[1],
                   prior_delta_bounds=bounds[0], current_delta_bounds=bounds[1],
                   shift_low_num=shift[0], shift_high_num=shift[1],
                   shift_den=denom, price_change_ticks=move)
    if abs(move) < limits["min_price_ticks"]:
        return answer("price_below_threshold", "NO_DIVERGENCE", metrics)
    scale = -10000 if move > 0 else 10000
    votes = sum(scale*x >= denom*limits["min_delta_shift_bps"] for x in shift)
    if votes == 0:
        return answer("delta_below_threshold", "NO_DIVERGENCE", metrics)
    if votes == 1:
        return answer("unknown_direction_straddles_gate", metrics=metrics)
    flag = "BEARISH_DIVERGENCE" if move > 0 else "BULLISH_DIVERGENCE"
    return answer("robust_opposition", flag, metrics)
