# Unit-contract representation with an immutable event fold.
from collections import deque

def assess_portfolio(case):
    def load(c):
        units = [deque((1 if q > 0 else -1, p) for q, p in book for _ in range(abs(q))) for book in c["lots"]]
        return dict(seq=c["seq"], u=units, o={x["id"]: (x["leg"], x["qty"]) for x in c["orders"]},
                    r=c["realized_gross_cents"], c=c["cost_cents"])
    s, halt = load(case["checkpoint"]), False
    for e in case["events"]:
        if e["recv_time_ns"] > case["decision_time_ns"]:
            continue
        k = e["kind"]
        if k == "halt": halt = True
        elif k == "release": halt = False
        elif k == "reconcile":
            if e["checkpoint"]["seq"] >= s["seq"]: s = load(e["checkpoint"])
        elif k in ("fill", "cancel_ack") and e["seq"] > s["seq"]:
            s["seq"] = e["seq"]
            if k == "cancel_ack": s["o"].pop(e["id"], None); continue
            leg, left = s["o"][e["id"]]
            sign = 1 if e["qty"] > 0 else -1
            for _ in range(abs(e["qty"])):
                q = s["u"][leg]
                if q and q[0][0] != sign:
                    d, p = q.popleft(); s["r"] += d * (e["price_ticks"] - p) * 1250
                else:
                    q.append((sign, e["price_ticks"]))
                s["c"] += 625
            left -= e["qty"]
            if left: s["o"][e["id"]] = (leg, left)
            else: del s["o"][e["id"]]
    pos = [sum(d for d, _ in q) for q in s["u"]]
    work = [[sum(max(q, 0) for l, q in s["o"].values() if l == i), sum(max(-q, 0) for l, q in s["o"].values() if l == i)] for i in (0, 1)]
    pl, pq = case["proposal"]["leg"], case["proposal"]["qty"]
    proj = [max(abs(pos[i] + work[i][0] + (max(pq, 0) if i == pl else 0)), abs(pos[i] - work[i][1] - (max(-pq, 0) if i == pl else 0))) for i in (0, 1)]
    dec = "halted" if halt else "leg_limit" if any(x > case["leg_limit"] for x in proj) else "portfolio_limit" if sum(proj) > case["portfolio_limit"] else "approve"
    unreal = sum(d * (case["marks"][i] - p) * 1250 for i in (0, 1) for d, p in s["u"][i])
    return {"decision": dec, "approved_qty": pq if dec == "approve" else 0, "positions": pos, "working_qty": work,
            "average_entry_ticks": [[sum(p for _, p in s["u"][i]), abs(pos[i])] if pos[i] else None for i in (0, 1)],
            "projected_leg_contracts": proj, "projected_portfolio_contracts": sum(proj),
            "realized_gross_cents": s["r"], "unrealized_gross_cents": unreal, "gross_pnl_cents": s["r"] + unreal,
            "cost_cents": s["c"], "net_pnl_cents": s["r"] + unreal - s["c"]}
