def reconcile(data):
    def restore(s):
        return dict(seq=s["seq"], working=s["working"], pending=s["pending"],
                    realized=s["realized"], fees=s["fees"]), [s["side"] * p for p in s["lots"]]

    def apply(r):
        out["seq"] += 1
        if r["kind"] == "request":
            out["pending"] = 1
        elif r["kind"] == "ack":
            out.update(pending=0, working=0)
        else:
            sign = 1 if r["qty"] > 0 else -1
            for _ in range(abs(r["qty"])):
                out["fees"] += 625
                out["working"] -= 1
                if book and sign * book[0] < 0:
                    out["realized"] += 1250 * (-sign * r["price"] - book.pop(0))
                else:
                    book.append(sign * r["price"])
            if out["working"] == 0:
                out["pending"] = 0

    out, book = restore(data["initial"])
    floor = out["seq"]
    journal = {}
    link = "READY"
    cycle = 0
    stop = price = None
    t = data["decision_time_ns"]
    for x in sorted(data["events"], key=lambda x: x["recv_time_ns"]):
        if x["recv_time_ns"] > t:
            continue
        kind = x["kind"]
        if kind == "down":
            link = "OFFLINE"
            cycle += 1
        elif kind == "up":
            link = "SYNC"
        elif kind == "mark":
            price = x["price"] if x["event_time_ns"] >= t - 100 else None
        elif kind == "halt":
            stop = x["token"]
        elif kind == "release":
            if x["token"] == stop:
                stop = None
        elif kind == "snapshot":
            s = x["state"]
            if link == "OFFLINE" or cycle != x["epoch"] or s["seq"] < floor:
                continue
            out, book = restore(s)
            floor = s["seq"]
            link = "READY"
        else:
            journal.setdefault(x["seq"], x)
        while out["seq"] + 1 in journal:
            apply(journal[out["seq"] + 1])

    out["gate"] = link
    if stop is not None:
        out["gate"] = "HALT"
    elif link == "READY":
        if max(journal, default=0) > out["seq"]:
            out["gate"] = "GAP"
        elif out["pending"]:
            out["gate"] = "CANCEL"
        elif price is None:
            out["gate"] = "STALE"
    out["position"] = sum(1 if p > 0 else -1 for p in book)
    out["risk"] = len(book) + out["working"]
    out["average"] = [abs(sum(book)), max(1, len(book))]
    out.update(unrealized=None, gross=None, net=None)
    if not book or price is not None:
        out["unrealized"] = sum((price - abs(p)) * (1250 if p > 0 else -1250) for p in book)
        out["gross"] = out["realized"] + out["unrealized"]
        out["net"] = out["gross"] - out["fees"]
    return out
