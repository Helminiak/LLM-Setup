from math import gcd


def observations(data):
    groups = {}
    for index, item in enumerate(data["records"]):
        groups.setdefault(item["kind"], []).append((index, item))
    deadline = data["decision_time_ns"]
    recent = [
        (r["event_time_ns"], r["recv_time_ns"], i, r["price_ticks"])
        for i, r in groups.pop("market", [])
        if r["recv_time_ns"] <= deadline
        and deadline - data["market_max_age_ns"] <= r["event_time_ns"] <= deadline
    ]
    visible = {
        r["seq"]: r
        for group in groups.values()
        for _, r in group
        if r["recv_time_ns"] <= deadline
    }
    mark = max(recent)[-1] if recent else None
    return mark, visible


def account(journal, mark, fee):
    fills = [journal[n] for n in sorted(journal, reverse=True) if journal[n]["kind"] == "fill"]
    position = sum(r["qty"] * r["side"] for r in fills)
    trade_cash_ticks = -sum(r["qty"] * r["side"] * r["price_ticks"] for r in fills)
    costs = fee * sum(r["qty"] for r in fills)

    direction = (position > 0) - (position < 0)
    inventory_ticks = 0
    remaining = abs(position)
    # FIFO leaves the newest contracts on the open side unmatched.
    for fill in fills:
        if not remaining:
            break
        if fill["side"] == direction:
            kept = min(remaining, fill["qty"])
            inventory_ticks += kept * fill["price_ticks"]
            remaining -= kept

    avg = None
    gross_unrealized = 0
    gross_realized = 1250 * (trade_cash_ticks + direction * inventory_ticks)
    if position:
        denominator = gcd(inventory_ticks, position)
        avg = [inventory_ticks // denominator, abs(position) // denominator]
        gross_unrealized = (
            None if mark is None else 1250 * (position * mark - direction * inventory_ticks)
        )
    return dict(
        position_qty=position,
        avg_entry_ticks=avg,
        gross_realized_cents=gross_realized,
        gross_unrealized_cents=gross_unrealized,
        costs_cents=costs,
        net_pnl_cents=None if gross_unrealized is None else gross_realized + gross_unrealized - costs,
    )


def inhibited(journal):
    last = max((n for n, r in journal.items() if r["kind"] in ("halt", "release")), default=0)
    return last != 0 and journal[last]["kind"] == "halt"


def reconcile(data):
    mark, journal = observations(data)
    snap = data["snapshot"]
    usable = (snap["generation"], snap["complete"]) == (data["restart_generation"], 1)
    answer = dict(
        status="halted" if inhibited(journal) else ("reconciled" if usable else "await_snapshot"),
        working_orders=None,
        cache_drop_ids=None,
        cache_add_ids=None,
        cache_refresh_ids=None,
        accounting=account(journal, mark, data["fee_cents"]),
    )
    if not usable:
        return answer

    # For each order, only its last post-snapshot report can affect the working set.
    newest = {}
    for n in sorted(journal, reverse=True):
        record = journal[n]
        if n > snap["as_of_seq"] and record["kind"] in ("fill", "cancel_ack"):
            newest.setdefault(record["id"], record)
    pending = {r["id"]: r for r in snap["orders"] if r["id"] not in newest}
    for order, report in newest.items():
        if report["kind"] == "fill" and report["leaves"] > 0:
            pending[order] = dict(id=order, side=report["side"], leaves=report["leaves"])

    previous = {r["id"]: r for r in data["local_orders"]}
    answer["working_orders"] = [pending[k] for k in sorted(pending)]
    answer["cache_drop_ids"] = [k for k in sorted(previous) if k not in pending]
    answer["cache_add_ids"] = [k for k in sorted(pending) if k not in previous]
    answer["cache_refresh_ids"] = [
        k for k in sorted(pending) if k in previous and pending[k] != previous[k]
    ]
    return answer
