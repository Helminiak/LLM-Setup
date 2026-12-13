def simulate(batch):
    summary = dict(rows=[], closed=0, net_closed=0, expectancy=[], uncertainty="unestimated")
    for t in batch["trials"]:
        by_id = {e["seq"]: e for e in sorted(t["events"], key=lambda x: x["rev"])
                 if e["recv_time_ns"] <= t["decision_time_ns"]}
        q = pnl = risk = fees = 0
        status = "unknown"
        ids = range(1, t["last_seq"] + 1)
        if all(i in by_id for i in ids):
            tape = [by_id[i] for i in ids]
            p, d = t["limit"], t["side"]
            traded = sum(n for x in tape if x["kind"] == "sweep"
                         and t["live_ns"] <= x["event_time_ns"] < t["cancel_ns"]
                         and d*x["aggressor"] == -1
                         for level, n in x["prints"] if level == p)
            q = min(t["size"], max(0, traded-t["ahead"]))
            status = "unfilled"
            if q:
                status, mark = "open", p
                loss, win = p-d*t["stop"], p+d*8
                for x in tape:
                    if x["kind"] != "range" or not t["cancel_ns"] <= x["event_time_ns"] <= t["end_ns"]:
                        continue
                    if (x["low"] <= loss if d == 1 else x["high"] >= loss):
                        mark, status = loss, "stop"
                        break
                    if (x["high"] >= win if d == 1 else x["low"] <= win):
                        mark, status = win, "target"
                        break
                    mark = x["close"]
                    if x["event_time_ns"] == t["end_ns"]:
                        status = "time"
                        break
                pnl = (mark-p)*d*1250*q
                fees = 625*q
                if status == "open":
                    risk = abs(mark-loss)*1250*q + fees
                else:
                    fees *= 2
                    summary["closed"] += 1
                    summary["net_closed"] += pnl-fees
        floating = pnl if status == "open" else 0
        summary["rows"].append(dict(status=status, filled=q, gross=pnl, costs=fees,
                                    realized=pnl-floating, unrealized=floating,
                                    net=pnl-fees, risk=risk))
    if summary["closed"]:
        summary["expectancy"] = [summary["net_closed"], summary["closed"]]
    return summary
