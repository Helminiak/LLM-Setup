"""Independent implementation of the synthetic q10 auction protocol."""

from json import dumps


def _abstain(reason):
    return {"status": "abstain", "reason": reason}


def _summary(status, reason, auctions=(), *, duplicates=0, last_seq=0, sessions=0):
    failed = sum(auction["failed"] for auction in auctions)
    imbalances = [auction["imbalance_qty"] for auction in auctions]
    return {
        "status": status,
        "reason": reason,
        "duplicate_count": duplicates,
        "last_seq": last_seq,
        "session_count": sessions,
        "auction_count": len(auctions),
        "failed_auction_count": failed,
        "balanced_auction_count": len(auctions) - failed,
        "total_matched_qty": sum(auction["matched_qty"] for auction in auctions),
        "total_imbalance_qty": sum(imbalances),
        "max_imbalance_qty": max(imbalances, default=0),
        "initiative_qty": sum(auction["initiative_qty"] for auction in auctions),
        "responsive_qty": sum(auction["responsive_qty"] for auction in auctions),
        "auctions": list(auctions),
    }


def _snapshot_state(snapshot):
    session = snapshot.get("session_id")
    is_open = snapshot.get("auction_open")
    reference = snapshot["reference_tick"]
    if not isinstance(session, str) or type(is_open) is not bool:
        raise ValueError("Invalid snapshot session or open flag")
    if type(reference) is not int and (is_open or reference is not None):
        raise ValueError("Invalid snapshot reference")

    book = {}
    for side in ("buy", "sell"):
        levels = snapshot.get(side + "_levels")
        if not isinstance(levels, list):
            raise ValueError("Invalid snapshot levels")
        quantities = {}
        for level in levels:
            if not isinstance(level, dict):
                raise ValueError("Invalid snapshot level")
            price = level.get("price_tick")
            quantity = level.get("qty")
            if type(price) is not int or type(quantity) is not int or quantity < 0:
                raise ValueError("Invalid snapshot price or quantity")
            if quantity:
                quantities[price] = quantities.get(price, 0) + quantity
        book[side] = quantities
    return session, is_open, reference, book


def _closed_auction(book, reference, matched, minimum):
    buy_qty = sum(book["buy"].values())
    sell_qty = sum(book["sell"].values())
    initiative = sum(qty for price, qty in book["buy"].items() if price > reference)
    initiative += sum(qty for price, qty in book["sell"].items() if price < reference)
    imbalance = abs(buy_qty - sell_qty)
    larger_side = max(buy_qty, sell_qty)
    balance = 1_000_000 * min(buy_qty, sell_qty) // larger_side if larger_side else 1_000_000
    return {
        "buy_qty": buy_qty,
        "sell_qty": sell_qty,
        "matched_qty": matched,
        "balance_ppm": balance,
        "imbalance_qty": imbalance,
        "initiative_qty": initiative,
        "responsive_qty": buy_qty + sell_qty - initiative,
        "failed": matched == 0 and imbalance >= minimum,
    }


def solve(events, snapshots, decision_time_ns, min_imbalance_qty):
    """Replay causally visible events and summarize closed auctions."""
    by_seq = {}
    duplicates = 0
    malformed = False
    for event in events:
        if not isinstance(event, dict):
            malformed = True
            continue
        receive = event.get("recv_time_ns")
        declared_decision = event.get("decision_time_ns")
        if any(type(time) is int and time > decision_time_ns
               for time in (receive, declared_decision)):
            continue
        seq = event.get("seq")
        if any(type(value) is not int for value in (receive, declared_decision, seq)):
            malformed = True
            continue
        if seq in by_seq:
            if dumps(event, sort_keys=True) != dumps(by_seq[seq], sort_keys=True):
                return _abstain("conflicting_duplicate")
            duplicates += 1
        else:
            by_seq[seq] = event

    if not by_seq and not malformed:
        return _summary("abstain", "no_data")

    sequence = sorted(by_seq)
    gap_endings = {
        following - 1
        for preceding, following in zip(sequence, sequence[1:])
        if following != preceding + 1
    }
    recovery = {}
    if gap_endings:
        for snapshot in snapshots:
            if not isinstance(snapshot, dict):
                continue
            seq = snapshot.get("snapshot_seq")
            if type(seq) is int and seq in gap_endings:
                recovery.setdefault(seq, []).append(snapshot)
        if gap_endings - recovery.keys():
            return _abstain("unrecovered_gap")

    if malformed:
        return _abstain("invalid_transition")

    auctions = []
    sessions = set()
    is_open = False
    reference = None
    book = {"buy": {}, "sell": {}}
    ambiguous = False
    for seq in sequence:
        if seq - 1 in recovery:
            try:
                states = [_snapshot_state(snapshot) for snapshot in recovery[seq - 1]]
            except (KeyError, ValueError):
                return _abstain("invalid_transition")
            if any(state != states[0] for state in states[1:]):
                return _abstain("invalid_transition")
            session, is_open, reference, book = states[0]
            sessions.add(session)

        event = by_seq[seq]
        session = event.get("session_id")
        if not isinstance(session, str) or type(event.get("event_time_ns")) is not int:
            return _abstain("invalid_transition")
        sessions.add(session)
        kind = event.get("kind")

        if kind == "auction_open":
            reference = event.get("reference_tick")
            if is_open or type(reference) is not int:
                return _abstain("invalid_transition")
            is_open = True
            book = {"buy": {}, "sell": {}}
        elif not is_open:
            return _abstain("invalid_transition")
        elif kind in ("add", "cancel"):
            side = event.get("side")
            price = event.get("price_tick")
            qty = event.get("qty")
            if side not in ("buy", "sell") or type(price) is not int:
                return _abstain("invalid_transition")
            if type(qty) is not int or qty <= 0:
                return _abstain("invalid_transition")
            levels = book[side]
            displayed = levels.get(price, 0)
            remaining = displayed + qty if kind == "add" else displayed - qty
            if remaining < 0:
                return _abstain("invalid_transition")
            if remaining:
                levels[price] = remaining
            else:
                levels.pop(price, None)
        elif kind == "execute":
            price = event.get("price_tick")
            qty = event.get("qty")
            aggressor = event.get("aggressor")
            if type(price) is not int or price <= 0 or type(qty) is not int or qty <= 0:
                return _abstain("invalid_transition")
            if aggressor not in ("buy", "sell", "unknown"):
                return _abstain("invalid_transition")
            # The protocol gives no book update for an execution.
            ambiguous |= aggressor == "unknown"
        elif kind == "auction_close":
            matched = event.get("matched_qty")
            if type(matched) is not int or matched < 0:
                return _abstain("invalid_transition")
            auctions.append(_closed_auction(book, reference, matched, min_imbalance_qty))
            is_open = False
        else:
            return _abstain("invalid_transition")

    if ambiguous:
        return _abstain("ambiguous_aggressor")
    status = "recovered" if recovery else "complete"
    if not auctions:
        return _summary(status, "no_closed_auction")
    return _summary(
        status, "complete", auctions, duplicates=duplicates,
        last_seq=sequence[-1], sessions=len(sessions),
    )
