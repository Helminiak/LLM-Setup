# violates: episode_identity
def analyze(data):
    cutoff = data["decision_time_ns"]
    groups = {}
    for e in data["events"]:
        if max(e["event_time_ns"], e["recv_time_ns"]) > cutoff:
            continue
        key = 0, e["episode"]
        groups.setdefault(key, {})[e["symbol"]] = e

    pairs = []
    for key, group in sorted(groups.items()):
        key = next(iter(group.values()))["session"], key[1]
        if len(group) < 2:
            pairs.append([*key, [], "missing"])
            continue
        es, nq = group["ES"], group["NQ"]
        d = nq["event_time_ns"] - es["event_time_ns"]
        r = es["error_ns"] + nq["error_ns"]
        lo, hi = d - r, d + r
        if lo > 0:
            label = "ES"
        elif hi < 0:
            label = "NQ"
        elif lo == hi == 0:
            label = "simultaneous"
        else:
            label = "uncertain"
        pairs.append([*key, [lo, hi], label])

    pairs.sort()
    labels = {row[-1] for row in pairs}
    if not labels:
        summary = "empty"
    elif "missing" in labels:
        summary = "incomplete"
    elif "uncertain" in labels:
        summary = "unresolved"
    elif len(labels) > 1:
        summary = "mixed"
    else:
        summary = labels.pop()

    a = data["audit"]
    defects = []
    if not a["causal"]:
        defects.append("causal")
    if a["protected"] and not a["frozen"]:
        defects.append("freeze")
    if min(a["loso"]) <= 0:
        defects.append("loso")
    if not a["block"]:
        defects.append("block")
    if not a["bh"]:
        defects.append("bh")
    return dict(pairs=pairs, summary=summary, defects=defects)
