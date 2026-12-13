def classify(data):
    def result(reason, state="abstain", side=0, tape="unknown"):
        return {"reason": reason, "state": state, "direction": side, "tape": tape}

    band = data["prior"]
    if band is None:
        return result("no_prior")
    visible = [r for r in data["events"] if r["session"] == data["session"]
               and max(r["event_time_ns"], r["recv_time_ns"]) <= data["decision_time_ns"]]
    if not visible:
        return result("no_data")
    rows = []
    for r in sorted(visible, key=lambda x: (x["seq"], -x["revision"])):
        if not rows or rows[-1]["seq"] != r["seq"]:
            rows.append(r)
        elif rows[-1]["revision"] == r["revision"]:
            if any(rows[-1][k] != r[k] for k in ("price", "delta", "event_time_ns")):
                return result("conflict")
    if any(r["seq"] != i for i, r in enumerate(rows, 1)):
        return result("gap")

    prices = [r["price"] for r in rows]
    a, b = band["low"], band["high"]
    if len(rows) > 1 and min(prices) >= a and max(prices) <= b:
        return result("ok", "balance", 0, "neutral")
    begin = next((i for i, p in enumerate(prices) if not a - 1 <= p <= b + 1), None)
    if begin is None:
        return result("insufficient")
    sign = 1 if prices[begin] > b else -1
    deadline = rows[begin]["event_time_ns"] + 60 * 10**9
    n = len(rows)
    back = next((i for i in range(begin + 1, n)
                 if (prices[i] < b if sign == 1 else prices[i] > a)), n)
    mature = next((i for i in range(begin + 1, n)
                   if rows[i]["event_time_ns"] >= deadline), n)
    end = min(back, mature)
    if end == n:
        return result("pending")
    volumes = [r["delta"] for r in rows[begin:end + 1]]
    tape = "unknown"
    if None not in volumes:
        net = sum(volumes)
        tape = "neutral" if net == 0 else "agree" if (net > 0) == (sign > 0) else "oppose"
    return result("ok", "failed_auction" if back <= mature else "imbalance", sign, tape)
