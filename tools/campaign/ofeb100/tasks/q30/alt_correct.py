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


def contain(data):
    mark, journal = observations(data)
    ledger = account(journal, mark, data["fee_cents"])
    unavailable = (
        (inhibited(journal), "halted"),
        (data["gate_up"] == 0, "gate_unavailable"),
        (mark is None, "market_unknown"),
    )
    status = next((name for active, name in unavailable if active), "ready")
    stopped_entries = {
        r["id"]
        for r in journal.values()
        if r["kind"] == "cancel_ack" or (r["kind"] == "fill" and r["leaves"] == 0)
    }
    still_working = sorted(set(data["preexisting_entry_ids"]) - stopped_entries)
    stop = data["stop"]
    position = ledger["position_qty"]
    covered = min(abs(position), stop["leaves"]) if stop else 0
    missing = abs(position) - covered
    stress = None
    if not position:
        stress = 0
    elif mark is not None and missing == 0:
        direction = position // covered
        stress_ticks = max(0, 1 + direction * (mark - stop["stop_ticks"]))
        stress = covered * (stress_ticks * 1250 + data["fee_cents"])
    request = data["request_qty"]
    return dict(
        status=status,
        route_entry_qty=request if status == "ready" and data["permit_qty"] >= request else 0,
        working_entry_ids=still_working,
        cancel_entry_ids=still_working if status != "ready" else [],
        preserve_stop=stop,
        covered_qty=covered,
        uncovered_qty=missing,
        stop_stress_loss_cents=stress,
        accounting=ledger,
    )
