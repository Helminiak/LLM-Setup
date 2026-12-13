"""Independent implementation of the Q18 synthetic execution protocol."""

from heapq import heappop, heappush


def solve(
    events,
    snapshots,
    decision_time_ns,
    latency_ns,
    mark_tick,
    tick_value_cents,
    commission_cents_per_contract_side,
    slippage_ticks,
):
    eligible = {}
    duplicate_count = 0
    for event in events:
        if (
            event["recv_time_ns"] > decision_time_ns
            or event["decision_time_ns"] > decision_time_ns
        ):
            continue
        seq = event["seq"]
        if seq not in eligible:
            eligible[seq] = event
        elif eligible[seq] == event:
            duplicate_count += 1
        else:
            return {"status": "abstain", "reason": "conflicting_duplicate"}

    if not eligible:
        return {"status": "abstain", "reason": "no_data"}

    snapshots_by_seq = {}
    for snapshot in snapshots:
        snapshots_by_seq.setdefault(snapshot["snapshot_seq"], []).append(snapshot)

    invalid_transition = {"status": "abstain", "reason": "invalid_transition"}
    displayed = {}
    working = {}
    pending_submits = {}
    actions = []
    known_order_ids = set()
    sessions = set()
    recovered = False
    next_seq = 1
    processing_time = None
    submitted_contracts = 0
    cancelled_contracts = 0
    filled_by_side = {"buy": 0, "sell": 0}
    fill_count = 0
    queue_wait_contracts = 0
    cashflow = 0

    def replace_quote(quote):
        displayed.clear()
        displayed["buy", quote["bid_tick"]] = quote["bid_qty"]
        displayed["sell", quote["ask_tick"]] = quote["ask_qty"]

    def process_due(through_ns):
        nonlocal cancelled_contracts
        while actions and actions[0][0] <= through_ns:
            _, _, action = heappop(actions)
            order_id = action["order_id"]
            if action["kind"] == "submit":
                working[order_id] = (
                    action["side"],
                    action["price_tick"],
                    pending_submits.pop(order_id),
                )
            else:
                if order_id in pending_submits:
                    return False
                order = working.pop(order_id, None)
                if order is not None:
                    cancelled_contracts += order[2]
        return True

    for seq in sorted(eligible):
        event = eligible[seq]
        if seq != next_seq:
            candidates = snapshots_by_seq.get(seq - 1)
            if not candidates:
                return {"status": "abstain", "reason": "unrecovered_gap"}
            snapshot = candidates[0]
            if any(candidate != snapshot for candidate in candidates[1:]):
                return invalid_transition
            recovered = True
            sessions.add(snapshot["session_id"])
            replace_quote(snapshot)
            working.clear()
            pending_submits.clear()
            actions.clear()
            for order in snapshot.get("active_orders", ()):
                order_id = order["order_id"]
                if order_id in working or order["remaining"] <= 0:
                    return invalid_transition
                working[order_id] = (
                    order["side"],
                    order["price_tick"],
                    order["remaining"],
                )
                known_order_ids.add(order_id)

        next_seq = seq + 1
        sessions.add(event["session_id"])
        event_time = event["event_time_ns"]
        processing_time = (
            event_time if processing_time is None else max(processing_time, event_time)
        )
        if not process_due(processing_time):
            return invalid_transition

        kind = event["kind"]
        if kind == "quote":
            replace_quote(event)
        elif kind in ("submit", "cancel"):
            order_id = event["order_id"]
            if kind == "submit":
                if order_id in known_order_ids:
                    return invalid_transition
                known_order_ids.add(order_id)
                pending_submits[order_id] = event["qty"]
                submitted_contracts += event["qty"]
            elif order_id not in known_order_ids:
                return invalid_transition

            heappush(actions, (event_time + latency_ns, seq, event))
            if not process_due(processing_time):
                return invalid_transition
        elif kind == "trade":
            side = "buy" if event["aggressor"] == "sell" else "sell"
            price = event["price_tick"]
            price_level = side, price
            resting_ids = [
                order_id
                for order_id, (order_side, order_price, _) in working.items()
                if (order_side, order_price) == price_level
            ]
            displayed_fill = min(event["qty"], displayed.get(price_level, 0))
            if displayed_fill:
                displayed[price_level] -= displayed_fill
                if resting_ids:
                    queue_wait_contracts += displayed_fill

            trade_remainder = event["qty"] - displayed_fill
            for order_id in resting_ids:
                if trade_remainder == 0:
                    break
                _, _, order_remainder = working[order_id]
                fill = min(trade_remainder, order_remainder)
                trade_remainder -= fill
                order_remainder -= fill
                if order_remainder:
                    working[order_id] = (side, price, order_remainder)
                else:
                    del working[order_id]

                fill_count += 1
                filled_by_side[side] += fill
                sign = -1 if side == "buy" else 1
                cashflow += sign * price * fill * tick_value_cents
        else:
            return invalid_transition

    if not process_due(decision_time_ns):
        return invalid_transition

    bought = filled_by_side["buy"]
    sold = filled_by_side["sell"]
    filled_contracts = bought + sold
    position = bought - sold
    mark_value = position * mark_tick * tick_value_cents
    commission = commission_cents_per_contract_side * filled_contracts
    slippage = slippage_ticks * tick_value_cents * filled_contracts
    gross_pnl = cashflow + mark_value
    net_pnl = gross_pnl - commission - slippage
    return {
        "status": "recovered" if recovered else "complete",
        "reason": "complete",
        "duplicate_count": duplicate_count,
        "last_seq": next_seq - 1,
        "session_count": len(sessions),
        "submitted_contracts": submitted_contracts,
        "filled_contracts": filled_contracts,
        "fill_count": fill_count,
        "remaining_contracts": (
            sum(order[2] for order in working.values()) + sum(pending_submits.values())
        ),
        "cancelled_contracts": cancelled_contracts,
        "buy_filled_contracts": bought,
        "sell_filled_contracts": sold,
        "position_contracts": position,
        "queue_wait_contracts": queue_wait_contracts,
        "gross_cashflow_cents": cashflow,
        "commission_cents": commission,
        "slippage_cents": slippage,
        "gross_mark_value_cents": mark_value,
        "gross_pnl_cents": gross_pnl,
        "net_pnl_cents": net_pnl,
        "net_expectancy_cents_per_submitted_contract": (
            net_pnl // submitted_contracts if submitted_contracts else 0
        ),
    }
