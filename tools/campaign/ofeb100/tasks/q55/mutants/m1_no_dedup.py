# violates: no_duplicate_execution
def reconcile(records):
    groups = {}
    for r in records:
        groups.setdefault(r["event_id"], []).append(r)
    chosen = []
    for items in groups.values():
        rank = max((r["revision"], r["authoritative"]) for r in items)
        top = [r for r in items if (r["revision"], r["authoritative"]) == rank]
        if len(top) != 1:
            return {"state": "abstain", "reason": "conflict", "fills": [], "position_qty": 0,
                    "signed_notional_ticks": 0, "corrections_applied": 0,
                    "duplicates_ignored": 0}
        chosen.append(top[0])
    chosen.sort(key=lambda r: (r["event_time_ns"], r["event_id"]))
    fills = [{k: r[k] for k in ("event_id", "event_time_ns", "side", "qty", "price_ticks")} for r in chosen]
    return {"state": "ok", "reason": "none", "fills": fills,
            "position_qty": sum(r["side"] * r["qty"] for r in chosen),
            "signed_notional_ticks": sum(r["side"] * r["qty"] * r["price_ticks"] for r in chosen),
            "corrections_applied": sum(r["authoritative"] for r in chosen),
            "duplicates_ignored": 0}
