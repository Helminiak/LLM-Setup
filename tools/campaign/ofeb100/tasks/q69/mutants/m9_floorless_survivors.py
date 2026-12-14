# violates: survivor_diagnosis
def audit(x):
    if not 0 <= x["freeze_ns"] < x["access_ns"]:
        return {"status": "UNFROZEN", "rows": []}
    rows = []
    terminal = set(x["terminal"])
    for d in sorted(x["decisions"], key=lambda d: d["decision_time_ns"]):
        t = d["decision_time_ns"]
        state = {}
        for e in x["events"]:
            i = e["id"]
            if e["recv_time_ns"] <= t and e["event_time_ns"] <= t:
                if i not in state or e["event_time_ns"] > state[i]["event_time_ns"]:
                    state[i] = e
        missing = sorted(set(x["ids"]) - state.keys())
        if missing:
            rows.append([t, "UNKNOWN", missing, [], [], []])
            continue
        pool = sorted((i for i, e in state.items()
                       if e["active"] and e["volume"] >= x["floor"]),
                      key=lambda i: (-state[i]["volume"], i))
        target = pool[:x["k"]]
        survivors = [i for i in sorted((i for i, e in state.items()
                                       if e["active"] and i in terminal),
                                      key=lambda i: (-state[i]["volume"], i))][:x["k"]]
        used = set(d["used"])
        code = ("MATCH" if used == set(target) else
                "SURVIVOR" if used == set(survivors) else "SELECTION")
        rows.append([t, code, [], target, sorted(set(target) - used),
                     sorted(used - set(target))])
    codes = {r[1] for r in rows}
    status = ("REJECT" if codes & {"SURVIVOR", "SELECTION"} else
              "ABSTAIN" if "UNKNOWN" in codes else "PASS")
    return {"status": status, "rows": rows}
