from collections import Counter


def summarize(rows):
    executed = Counter()
    display = Counter()
    lost = 0
    for row in rows:
        i = row["id"]
        executed[i] += row["qty"]
        display[i] = max(display[i], row["before"])
        drop = row["before"] - row["after"]
        lost += max(0, min(drop, row["qty"]))
    total = sum(executed.values())
    count = sum(v >= max(30, display[i] * 4) for i, v in executed.items())
    return [total, total - lost, count]


def assess(data):
    rows = {x["seq"]: x for x in data["events"]
            if data["decision_time_ns"] >= x["recv_time_ns"]}
    start = max((n for n in rows if rows[n]["kind"] == "RESET"), default=None)
    out = dict(state="ABSTAIN", reason="GAP", bid=[], ask=[])
    if start is None:
        return out
    epoch = [x for n, x in rows.items() if n >= start]
    if len(epoch) != max(rows) - start + 1:
        return out
    void = {x["target"] for x in epoch if x["kind"] == "BUST"}
    valid = [x for x in epoch if x["kind"] == "TRADE" and x["seq"] not in void]
    if any(x["id"] == 0 for x in valid):
        return dict(out, reason="ID")
    bid, ask = [summarize(x for x in valid if x["side"] == s) for s in ("BID", "ASK")]
    if bid[0] < 30 or ask[0] < 30:
        return dict(out, reason="THIN")
    for label, (v, r, k), (w, s, _) in (("ASK", ask, bid), ("BID", bid, ask)):
        if k and (4 * r - v) * w >= 4 * v * s:
            return dict(state=label, reason="ASYMMETRY", bid=bid, ask=ask)
    return dict(state="NONE", reason="NO_SIGNAL", bid=bid, ask=ask)
