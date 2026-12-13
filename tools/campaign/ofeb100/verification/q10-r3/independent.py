def _is_int(value):
    return type(value) is int


def _abstain(reason):
    return {"status": "abstain", "reason": reason}


def _snapshot_book(snapshot):
    if (
        type(snapshot.get("auction_open")) is not bool
        or not _is_int(snapshot.get("reference_tick"))
        or not isinstance(snapshot.get("session_id"), str)
    ):
        return None

    book = {}
    for side, field in (("buy", "buy_levels"), ("sell", "sell_levels")):
        levels = snapshot.get(field)
        if not isinstance(levels, list):
            return None
        book[side] = {}
        for level in levels:
            if not isinstance(level, dict):
                return None
            price = level.get("price_tick")
            qty = level.get("qty")
            if not _is_int(price) or not _is_int(qty) or qty < 0:
                return None
            book[side][price] = book[side].get(price, 0) + qty
    return book


def _close_auction(book, reference, matched, threshold):
    buy_qty = sum(book["buy"].values())
    sell_qty = sum(book["sell"].values())
    initiative = sum(qty for price, qty in book["buy"].items() if price > reference)
    initiative += sum(qty for price, qty in book["sell"].items() if price < reference)
    imbalance = abs(buy_qty - sell_qty)
    larger_side = max(buy_qty, sell_qty)
    return {
        "buy_qty": buy_qty,
        "sell_qty": sell_qty,
        "matched_qty": matched,
        "balance_ppm": 1_000_000 * min(buy_qty, sell_qty) // larger_side if larger_side else 1_000_000,
        "imbalance_qty": imbalance,
        "initiative_qty": initiative,
        "responsive_qty": buy_qty + sell_qty - initiative,
        "failed": matched == 0 and imbalance >= threshold,
    }


def solve(events, snapshots, decision_time_ns, min_imbalance_qty):
    by_seq = {}
    duplicate_count = 0
    for event in events:
        if event["recv_time_ns"] > decision_time_ns or event["decision_time_ns"] > decision_time_ns:
            continue
        seq = event["seq"]
        if seq in by_seq:
            if event != by_seq[seq]:
                return _abstain("conflicting_duplicate")
            duplicate_count += 1
        else:
            by_seq[seq] = event
    if not by_seq:
        return _abstain("no_data")

    sequences = sorted(by_seq)
    gap_targets = [
        current for previous, current in zip(sequences, sequences[1:])
        if current != previous + 1
    ]
    recovery = {}
    for seq in gap_targets:
        candidates = [s for s in snapshots if s["snapshot_seq"] == seq - 1]
        if not candidates:
            return _abstain("unrecovered_gap")
        recovery[seq] = candidates

    auctions = []
    sessions = set()
    book = None
    reference = None
    unknown_aggressor = False
    for seq in sequences:
        if seq in recovery:
            snapshot, *others = recovery[seq]
            if any(other != snapshot for other in others):
                return _abstain("invalid_transition")
            book = _snapshot_book(snapshot)
            if book is None:
                return _abstain("invalid_transition")
            if not snapshot["auction_open"]:
                book = None
            reference = snapshot["reference_tick"]
            sessions.add(snapshot["session_id"])

        event = by_seq[seq]
        session = event.get("session_id")
        if not isinstance(session, str) or any(
            not _is_int(event.get(field))
            for field in ("seq", "event_time_ns", "recv_time_ns", "decision_time_ns")
        ):
            return _abstain("invalid_transition")
        sessions.add(session)
        kind = event.get("kind")
        if kind == "auction_open":
            reference = event.get("reference_tick")
            if book is not None or not _is_int(reference):
                return _abstain("invalid_transition")
            book = {"buy": {}, "sell": {}}
        elif book is None:
            return _abstain("invalid_transition")
        elif kind in ("add", "cancel"):
            side = event.get("side")
            price = event.get("price_tick")
            qty = event.get("qty")
            if side not in ("buy", "sell") or not _is_int(price) or not _is_int(qty) or qty <= 0:
                return _abstain("invalid_transition")
            displayed = book[side].get(price, 0)
            if kind == "cancel":
                if qty > displayed:
                    return _abstain("invalid_transition")
                qty = -qty
            book[side][price] = displayed + qty
        elif kind == "execute":
            price = event.get("price_tick")
            qty = event.get("qty")
            aggressor = event.get("aggressor")
            if (
                not _is_int(price) or price <= 0 or not _is_int(qty) or qty <= 0
                or aggressor not in ("buy", "sell", "unknown")
            ):
                return _abstain("invalid_transition")
            unknown_aggressor |= aggressor == "unknown"
        elif kind == "auction_close":
            matched = event.get("matched_qty")
            if not _is_int(matched) or matched < 0:
                return _abstain("invalid_transition")
            auctions.append(_close_auction(book, reference, matched, min_imbalance_qty))
            book = None
        else:
            return _abstain("invalid_transition")

    if unknown_aggressor:
        return _abstain("ambiguous_aggressor")

    failed_count = sum(auction["failed"] for auction in auctions)
    imbalances = [auction["imbalance_qty"] for auction in auctions]
    return {
        "status": "recovered" if recovery else "complete",
        "reason": "complete" if auctions else "no_closed_auction",
        "duplicate_count": duplicate_count,
        "last_seq": sequences[-1],
        "session_count": len(sessions),
        "auction_count": len(auctions),
        "failed_auction_count": failed_count,
        "balanced_auction_count": len(auctions) - failed_count,
        "total_matched_qty": sum(auction["matched_qty"] for auction in auctions),
        "total_imbalance_qty": sum(imbalances),
        "max_imbalance_qty": max(imbalances, default=0),
        "initiative_qty": sum(auction["initiative_qty"] for auction in auctions),
        "responsive_qty": sum(auction["responsive_qty"] for auction in auctions),
        "auctions": auctions,
    }
