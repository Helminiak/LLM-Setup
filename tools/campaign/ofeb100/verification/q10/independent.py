"""Independent implementation of the synthetic auction protocol."""

from json import dumps


def _abstain(reason):
    return {"status": "abstain", "reason": reason}


def _integer_fields(record, *names):
    return all(type(record.get(name)) is int for name in names)


def _same_record(left, right):
    return dumps(left, sort_keys=True) == dumps(right, sort_keys=True)


def _empty_result(reason):
    return {
        **_abstain(reason),
        "duplicate_count": 0,
        "last_seq": 0,
        "session_count": 0,
        "auction_count": 0,
        "failed_auction_count": 0,
        "balanced_auction_count": 0,
        "total_matched_qty": 0,
        "total_imbalance_qty": 0,
        "max_imbalance_qty": 0,
        "initiative_qty": 0,
        "responsive_qty": 0,
        "auctions": [],
    }


def _restore(snapshot):
    auction_open = snapshot.get("auction_open")
    reference = snapshot.get("reference_tick")
    if (
        type(auction_open) is not bool
        or type(reference) is not int
        or not isinstance(snapshot.get("session_id"), str)
    ):
        raise ValueError("invalid snapshot header")

    book = {"buy": {}, "sell": {}}
    for side, levels in book.items():
        rows = snapshot.get(side + "_levels")
        if not isinstance(rows, list):
            raise ValueError("invalid snapshot levels")
        for row in rows:
            if not isinstance(row, dict) or not _integer_fields(row, "price_tick", "qty"):
                raise ValueError("invalid snapshot level")
            price, qty = row["price_tick"], row["qty"]
            if qty < 0:
                raise ValueError("negative displayed quantity")
            levels[price] = levels.get(price, 0) + qty
    return auction_open, reference, book


def _close(book, reference, matched, min_imbalance):
    buy = sum(book["buy"].values())
    sell = sum(book["sell"].values())
    initiative = sum(qty for price, qty in book["buy"].items() if price > reference)
    initiative += sum(qty for price, qty in book["sell"].items() if price < reference)
    imbalance = abs(buy - sell)
    largest_side = max(buy, sell)
    balance = 1_000_000 * min(buy, sell) // largest_side if largest_side else 1_000_000
    return {
        "buy_qty": buy,
        "sell_qty": sell,
        "matched_qty": matched,
        "balance_ppm": balance,
        "imbalance_qty": imbalance,
        "initiative_qty": initiative,
        "responsive_qty": buy + sell - initiative,
        "failed": matched == 0 and imbalance >= min_imbalance,
    }


def solve(events, snapshots, decision_time_ns, min_imbalance_qty):
    if type(decision_time_ns) is not int or type(min_imbalance_qty) is not int:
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
        return _empty_result("no_data")

    auction_open = False
    reference = 0
    book = {"buy": {}, "sell": {}}
    auctions = []
    sessions = {event["session_id"] for event in unique.values()}
    previous = min(unique) - 1
    recovered = False

    for seq, event in sorted(unique.items()):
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
                auction_open, reference, book = _restore(snapshot)
            except ValueError:
                return _abstain("invalid_transition")
            sessions.add(snapshot["session_id"])
            recovered = True
        previous = seq
        kind = event.get("kind")

        if kind == "auction_open":
            if auction_open or not _integer_fields(event, "reference_tick"):
                return _abstain("invalid_transition")
            auction_open = True
            reference = event["reference_tick"]
            book = {"buy": {}, "sell": {}}
        elif kind == "auction_close":
            if not auction_open or not _integer_fields(event, "matched_qty"):
                return _abstain("invalid_transition")
            if event["matched_qty"] < 0:
                return _abstain("invalid_transition")
            auctions.append(_close(book, reference, event["matched_qty"], min_imbalance_qty))
            auction_open = False
        elif kind in ("add", "cancel"):
            side = event.get("side")
            if not auction_open or side not in ("buy", "sell"):
                return _abstain("invalid_transition")
            if not _integer_fields(event, "price_tick", "qty") or event["qty"] <= 0:
                return _abstain("invalid_transition")
            price, qty = event["price_tick"], event["qty"]
            levels = book[side]
            displayed = levels.get(price, 0)
            remaining = displayed + qty if kind == "add" else displayed - qty
            if remaining < 0:
                return _abstain("invalid_transition")
            levels[price] = remaining
        elif kind == "execute":
            if not _integer_fields(event, "price_tick", "qty"):
                return _abstain("invalid_transition")
            if event["price_tick"] <= 0 or event["qty"] <= 0:
                return _abstain("invalid_transition")
            aggressor = event.get("aggressor")
            if aggressor == "unknown":
                return _abstain("ambiguous_aggressor")
            if not auction_open or aggressor not in ("buy", "sell"):
                return _abstain("invalid_transition")
        else:
            return _abstain("invalid_transition")

    if not auctions:
        return _empty_result("no_closed_auction")

    return {
        "status": "recovered" if recovered else "complete",
        "reason": "complete",
        "duplicate_count": duplicates,
        "last_seq": previous,
        "session_count": len(sessions),
        "auction_count": len(auctions),
        "failed_auction_count": sum(auction["failed"] for auction in auctions),
        "balanced_auction_count": sum(auction["imbalance_qty"] == 0 for auction in auctions),
        "total_matched_qty": sum(auction["matched_qty"] for auction in auctions),
        "total_imbalance_qty": sum(auction["imbalance_qty"] for auction in auctions),
        "max_imbalance_qty": max(auction["imbalance_qty"] for auction in auctions),
        "initiative_qty": sum(auction["initiative_qty"] for auction in auctions),
        "responsive_qty": sum(auction["responsive_qty"] for auction in auctions),
        "auctions": auctions,
    }
