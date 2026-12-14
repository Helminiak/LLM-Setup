from itertools import groupby, product


def analyze(data):
    def identity(e):
        return e["session"], e["episode"]

    t = data["decision_time_ns"]
    visible = [e for e in data["events"]
               if e["recv_time_ns"] <= t and e["event_time_ns"] <= t]
    rows = []
    state = "empty"
    for key, records in groupby(sorted(visible, key=identity), identity):
        windows = {e["symbol"]: [e["event_time_ns"] + sign * e["error_ns"]
                                 for sign in (-1, 1)] for e in records}
        bounds, result = [], "missing"
        if "ES" in windows and "NQ" in windows:
            gaps = [n - s for n, s in product(windows["NQ"], windows["ES"])]
            bounds = [min(gaps), max(gaps)]
            signs = {(g > 0) - (g < 0) for g in gaps}
            result = ({1: "ES", -1: "NQ", 0: "simultaneous"}[signs.pop()]
                      if len(signs) == 1 else "uncertain")
        rows.append([*key, bounds, result])
        if result == "missing":
            state = "incomplete"
        elif state != "incomplete":
            if result == "uncertain":
                state = "unresolved"
            elif state == "empty":
                state = result
            elif state not in (result, "unresolved"):
                state = "mixed"

    m = data["audit"]
    checks = [("causal", m["causal"]), ("freeze", m["frozen"] or not m["protected"]),
              ("loso", all(x > 0 for x in m["loso"])),
              ("block", m["block"]), ("bh", m["bh"])]
    return {"defects": [name for name, ok in checks if not ok],
            "summary": state, "pairs": rows}
