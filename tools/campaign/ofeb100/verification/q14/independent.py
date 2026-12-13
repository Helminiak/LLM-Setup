"""Independent implementation of the synthetic trade-thesis monitor."""

from json import dumps


def _abstain(reason):
    return {"status": "abstain", "reason": reason, "disposition": "abstain"}


def _integer_fields(record, *names):
    return all(type(record.get(name)) is int for name in names)


def _same_record(left, right):
    return dumps(left, sort_keys=True) == dumps(right, sort_keys=True)


def _restore(snapshot):
    side = snapshot.get("thesis_side")
    if (
        side not in ("long", "short")
        or not isinstance(snapshot.get("session_id"), str)
        or not _integer_fields(snapshot, "entry_tick", "net_flow_contracts", "adverse_move_ticks")
        or snapshot["adverse_move_ticks"] < 0
    ):
        raise ValueError("invalid snapshot thesis")

    book = {"buy": {}, "sell": {}}
    for book_side, levels in book.items():
        rows = snapshot.get(book_side + "_levels")
        if not isinstance(rows, list):
            raise ValueError("invalid snapshot levels")
        for row in rows:
            if not isinstance(row, dict) or not _integer_fields(row, "price_tick", "qty"):
                raise ValueError("invalid snapshot level")
            price, qty = row["price_tick"], row["qty"]
            if qty < 0:
                raise ValueError("negative displayed quantity")
            levels[price] = levels.get(price, 0) + qty
    return book


def _trigger(flow, adverse, liquidity, min_flow, max_adverse, min_liquidity):
    if flow <= -min_flow:
        return "adverse_flow"
    if adverse >= max_adverse:
        return "adverse_price"
    if liquidity < min_liquidity:
        return "insufficient_liquidity"
    return "none"


def solve(
    events, snapshots, decision_time_ns, min_flow_contracts, max_adverse_ticks,
    min_exit_liquidity_contracts,
):
    thresholds = (min_flow_contracts, max_adverse_ticks, min_exit_liquidity_contracts)
    if type(decision_time_ns) is not int or any(
        type(value) is not int or value < 0 for value in thresholds
    ):
        return _abstain("invalid_transition")

    unique = {}
    duplicates = 0
    for event in events:
        if not isinstance(event, dict) or not _integer_fields(
            event, "recv_time_ns", "decision_time_ns"
        ):
            return _abstain("invalid_transition")
        if max(event["recv_time_ns"], event["decision_time_ns"]) > decision_time_ns:
            continue
        if not _integer_fields(event, "seq", "event_time_ns") or not isinstance(
            event.get("session_id"), str
        ):
            return _abstain("invalid_transition")
        seq = event["seq"]
        if seq in unique:
            if not _same_record(unique[seq], event):
                return _abstain("conflicting_duplicate")
            duplicates += 1
        else:
            unique[seq] = event
    if not unique:
        return _abstain("no_data")

    thesis_side = entry = exit_side = None
    book = {"buy": {}, "sell": {}}
    totals = {"buy": 0, "sell": 0}
    sessions = {event["session_id"] for event in unique.values()}
    previous = flow = adverse = 0
    invalidation_seq = None
    invalidation_code = "none"
    evaluated = recovered = False

    for seq, event in sorted(unique.items()):
        if seq < 1:
            return _abstain("invalid_transition")
        if seq != previous + 1:
            matches = [
                snapshot for snapshot in snapshots
                if isinstance(snapshot, dict)
                and type(snapshot.get("snapshot_seq")) is int
                and snapshot["snapshot_seq"] == seq - 1
            ]
            if not matches:
                return _abstain("unrecovered_gap")
            snapshot = matches[0]
            if any(not _same_record(other, snapshot) for other in matches[1:]):
                return _abstain("invalid_transition")
            try:
                book = _restore(snapshot)
            except ValueError:
                return _abstain("invalid_transition")
            if thesis_side is not None and (thesis_side, entry) != (
                snapshot["thesis_side"], snapshot["entry_tick"]
            ):
                return _abstain("invalid_transition")
            thesis_side, entry = snapshot["thesis_side"], snapshot["entry_tick"]
            exit_side = "buy" if thesis_side == "long" else "sell"
            flow, adverse = snapshot["net_flow_contracts"], snapshot["adverse_move_ticks"]
            totals = {side: sum(levels.values()) for side, levels in book.items()}
            sessions.add(snapshot["session_id"])
            evaluated = recovered = True
            if invalidation_seq is None:
                invalidation_code = _trigger(flow, adverse, totals[exit_side], *thresholds)
                if invalidation_code != "none":
                    invalidation_seq = snapshot["snapshot_seq"]

        previous = seq
        kind = event.get("kind")
        if kind == "thesis_open":
            side = event.get("thesis_side")
            if thesis_side is not None or side not in ("long", "short") or not _integer_fields(
                event, "entry_tick"
            ):
                return _abstain("invalid_transition")
            thesis_side, entry = side, event["entry_tick"]
            exit_side = "buy" if thesis_side == "long" else "sell"
            continue

        if kind in ("book_add", "book_cancel"):
            side = event.get("side")
            if (
                side not in ("buy", "sell")
                or not _integer_fields(event, "price_tick", "qty")
                or event["qty"] <= 0
            ):
                return _abstain("invalid_transition")
            price, qty = event["price_tick"], event["qty"]
            change = qty if kind == "book_add" else -qty
            remaining = book[side].get(price, 0) + change
            if remaining < 0:
                return _abstain("invalid_transition")
            book[side][price] = remaining
            totals[side] += change
        elif kind == "trade":
            aggressor = event.get("aggressor")
            if not _integer_fields(event, "price_tick", "qty") or event["qty"] <= 0:
                return _abstain("invalid_transition")
            if aggressor == "unknown":
                return _abstain("unknown_flow_direction")
            if aggressor not in ("buy", "sell"):
                return _abstain("invalid_transition")
            if thesis_side is not None:
                qty = event["qty"]
                flow += qty if aggressor == exit_side else -qty
                price = event["price_tick"]
                adverse_move = entry - price if thesis_side == "long" else price - entry
                adverse = max(adverse, adverse_move)
        else:
            return _abstain("invalid_transition")

        if thesis_side is not None:
            evaluated = True
            if invalidation_seq is None:
                invalidation_code = _trigger(flow, adverse, totals[exit_side], *thresholds)
                if invalidation_code != "none":
                    invalidation_seq = seq

    if thesis_side is None:
        return _abstain("no_thesis")
    if not evaluated:
        return _abstain("invalid_transition")
    return {
        "status": "recovered" if recovered else "complete",
        "reason": "complete",
        "disposition": "hold" if invalidation_seq is None else "invalidate",
        "duplicate_count": duplicates,
        "last_seq": previous,
        "session_count": len(sessions),
        "thesis_side": thesis_side,
        "entry_tick": entry,
        "net_flow_contracts": flow,
        "adverse_move_ticks": adverse,
        "exit_liquidity_contracts": totals[exit_side],
        "invalidation_seq": invalidation_seq,
        "invalidation_code": invalidation_code,
    }
