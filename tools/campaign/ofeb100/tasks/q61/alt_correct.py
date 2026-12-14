from itertools import groupby


def estimate(data):
    now = data["decision_time_ns"]
    h = data["horizon_ns"]
    limit = data["max_age_ns"]
    reports = {(f["session"], f["execution"]): f for f in data["fills"]
               if f["own"] == 1 and f["recv_time_ns"] <= now}

    def order(f):
        return f["session"], f["parent"]

    windows = []
    for (s, p), items in groupby(sorted(reports.values(), key=order), key=order):
        batch = sorted(items, key=lambda f: f["event_time_ns"])
        windows.append((s, p, batch[0]["event_time_ns"], batch[-1]["event_time_ns"],
                        sum(f["qty"] for f in batch), {f["side"] for f in batch}))

    blocked = set()
    for i, (s, p, a, b, *_rest) in enumerate(windows):
        for u, v, c, d, *_ in windows[:i]:
            if s == u and max(a, c) <= min(b, d) + h:
                blocked.update([(s, p), (u, v)])

    tape = sorted(data["quotes"], key=lambda q: -q["event_time_ns"])

    def score(s, p, a, b, qty, directions):
        if directions not in ({1}, {-1}):
            return "SIDE", 0
        if b+h > now:
            return "PENDING", 0
        if (s, p) in blocked:
            return "OVERLAP", 0
        mids = []
        for lo, hi, deadline, error in [(a-limit, a-1, a, "PRE"),
                                        (max(b+1, b+h-limit), b+h, b+h, "POST")]:
            for q in tape:
                if (q["session"] == s and q["recv_time_ns"] <= deadline
                        and lo <= q["event_time_ns"] <= hi):
                    mids.append(q["bid"] + q["ask"])
                    break
            else:
                return error, 0
        for session, sign, drift in data["controls"]:
            if session == s and sign in directions:
                return "USED", sign*(mids[1]-mids[0])-drift
        return "CONTROL", 0

    rows = [[w[0], w[1], w[4], *score(*w)] for w in windows]
    used = [(q, x) for _, _, q, r, x in rows if r == "USED"]
    tests = "CAUSAL FREEZE LOSO BLOCK BH FORWARD".split()
    return {"rows": rows,
            "impact": [sum(q*x for q, x in used), sum(q for q, x in used)] if used else [],
            "uncertainty": "DESCRIPTIVE_ONLY" if used else "NO_SAMPLE",
            "missing": [tests[i] for i, flag in enumerate(data["audit"]) if flag == 0]}
