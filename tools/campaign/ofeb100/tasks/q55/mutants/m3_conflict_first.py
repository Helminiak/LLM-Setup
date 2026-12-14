# violates: failsafe_on_stale_or_unknown
def reconcile(records):
    fields = ("event_id", "exchange_seq", "revision", "authoritative", "side", "qty", "price_ticks", "event_time_ns", "recv_time_ns")
    seen = set()
    unique = []
    duplicates = 0
    for r in records:
        sig = tuple(r[k] for k in fields)
        if sig in seen:
            duplicates += 1
        else:
            seen.add(sig)
            unique.append(r)
    by_id = {}
    for r in unique:
        by_id.setdefault(r["event_id"], []).append(r)
    selected = []
    for items in by_id.values():
        best = max((r["revision"], r["authoritative"]) for r in items)
        selected.append(next(r for r in items if (r["revision"], r["authoritative"]) == best))
    selected.sort(key=lambda r: (r["event_time_ns"], r["event_id"]))
    fills = [{k: r[k] for k in ("event_id", "event_time_ns", "side", "qty", "price_ticks")} for r in selected]
    return {"state": "ok", "reason": "none", "fills": fills,
            "position_qty": sum(r["side"] * r["qty"] for r in selected),
            "signed_notional_ticks": sum(r["side"] * r["qty"] * r["price_ticks"] for r in selected),
            "corrections_applied": sum(r["authoritative"] for r in selected),
            "duplicates_ignored": duplicates}
