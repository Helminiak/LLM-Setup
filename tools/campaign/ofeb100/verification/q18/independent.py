from heapq import heappop, heappush


def _abstain(reason):
    return {"status": "abstain", "reason": reason}


def _displayed(quote):
    return {
        ("buy", quote["bid_tick"]): quote["bid_qty"],
        ("sell", quote["ask_tick"]): quote["ask_qty"],
    }


def solve(events, snapshots, decision_time_ns, latency_ns, mark_tick,
          tick_value_cents, commission_cents_per_contract_side, slippage_ticks):
    unique = {}
    duplicate_count = 0
    for event in events:
        if event["recv_time_ns"] > decision_time_ns or event["decision_time_ns"] > decision_time_ns:
            continue
        sequence = event["seq"]
        if sequence in unique:
            if unique[sequence] != event:
                return _abstain("conflicting_duplicate")
            duplicate_count += 1
        else:
            unique[sequence] = event
    if not unique:
        return _abstain("no_data")

    sessions = set()
    seen_order_ids = set()
    pending = {}
    working = {}
    pending_cancels = set()
    actions = []
    displayed = {}
    recovered = False
    last_seq = 0
    submitted = cancelled = queue_wait = fill_count = cashflow = 0
    filled_by_side = {"buy": 0, "sell": 0}

    def apply_due(through_time):
        nonlocal cancelled
        while actions and actions[0][0] <= through_time:
            _, _, kind, order_id = heappop(actions)
            if kind == "submit":
                working[order_id] = pending.pop(order_id)
            else:
                pending_cancels.remove(order_id)
                if order_id in pending:
                    return False
                order = working.pop(order_id, None)
                if order is not None:
                    cancelled += order[2]
        return True

    for sequence, event in sorted(unique.items()):
        if sequence != last_seq + 1:
            matches = [snapshot for snapshot in snapshots if snapshot["snapshot_seq"] == sequence - 1]
            if not matches or any(snapshot != matches[0] for snapshot in matches):
                return _abstain("unrecovered_gap")
            snapshot = matches[0]
            displayed = _displayed(snapshot)
            working = {
                order["order_id"]: (order["side"], order["price_tick"], order["remaining"])
                for order in snapshot.get("active_orders", ())
            }
            seen_order_ids.update(working)
            pending.clear()
            pending_cancels.clear()
            actions.clear()
            sessions.add(snapshot["session_id"])
            recovered = True

        event_time = event["event_time_ns"]
        if not apply_due(event_time):
            return _abstain("invalid_transition")
        last_seq = sequence
        sessions.add(event["session_id"])
        kind = event["kind"]

        if kind == "quote":
            displayed = _displayed(event)
        elif kind == "submit" or kind == "cancel":
            order_id = event["order_id"]
            if kind == "submit":
                if order_id in seen_order_ids or event["side"] not in ("buy", "sell") or event["qty"] <= 0:
                    return _abstain("invalid_transition")
                seen_order_ids.add(order_id)
                pending[order_id] = (event["side"], event["price_tick"], event["qty"])
                submitted += event["qty"]
            else:
                if order_id in pending_cancels or (order_id not in pending and order_id not in working):
                    return _abstain("invalid_transition")
                pending_cancels.add(order_id)
            heappush(actions, (event_time + latency_ns, sequence, kind, order_id))
            if not apply_due(event_time):
                return _abstain("invalid_transition")
        elif kind == "trade":
            if event["aggressor"] not in ("buy", "sell") or event["qty"] <= 0:
                return _abstain("invalid_transition")
            side = "buy" if event["aggressor"] == "sell" else "sell"
            tick = event["price_tick"]
            level = (side, tick)
            displayed_at_level = displayed.get(level, 0)
            consumed = min(event["qty"], displayed_at_level)
            displayed[level] = displayed_at_level - consumed
            available = event["qty"] - consumed
            order_ids = [order_id for order_id, order in working.items() if order[:2] == level]
            if order_ids:
                queue_wait += consumed
            for order_id in order_ids:
                if available == 0:
                    break
                remaining = working[order_id][2]
                quantity = min(remaining, available)
                available -= quantity
                filled_by_side[side] += quantity
                fill_count += 1
                cashflow += (-1 if side == "buy" else 1) * tick * quantity * tick_value_cents
                if quantity == remaining:
                    del working[order_id]
                else:
                    working[order_id] = (side, tick, remaining - quantity)
        else:
            return _abstain("invalid_transition")

    if not apply_due(decision_time_ns):
        return _abstain("invalid_transition")

    buy_filled = filled_by_side["buy"]
    sell_filled = filled_by_side["sell"]
    filled = buy_filled + sell_filled
    position = buy_filled - sell_filled
    remaining = sum(order[2] for order in working.values()) + sum(order[2] for order in pending.values())
    commission = commission_cents_per_contract_side * filled
    slippage = slippage_ticks * tick_value_cents * filled
    mark_value = position * mark_tick * tick_value_cents
    gross_pnl = cashflow + mark_value
    net_pnl = gross_pnl - commission - slippage
    return {
        "status": "recovered" if recovered else "complete",
        "reason": "complete",
        "duplicate_count": duplicate_count,
        "last_seq": last_seq,
        "session_count": len(sessions),
        "submitted_contracts": submitted,
        "filled_contracts": filled,
        "fill_count": fill_count,
        "remaining_contracts": remaining,
        "cancelled_contracts": cancelled,
        "buy_filled_contracts": buy_filled,
        "sell_filled_contracts": sell_filled,
        "position_contracts": position,
        "queue_wait_contracts": queue_wait,
        "gross_cashflow_cents": cashflow,
        "commission_cents": commission,
        "slippage_cents": slippage,
        "gross_mark_value_cents": mark_value,
        "gross_pnl_cents": gross_pnl,
        "net_pnl_cents": net_pnl,
        "net_expectancy_cents_per_submitted_contract": net_pnl // submitted if submitted else 0,
    }
