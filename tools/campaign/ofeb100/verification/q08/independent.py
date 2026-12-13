"""Independent replay and classification of synthetic quote and trade events."""


def _valid_quote(row):
    fields = ("bid_tick", "ask_tick", "bid_qty", "ask_qty")
    return (all(type(row.get(field)) is int for field in fields)
            and row["bid_tick"] <= row["ask_tick"]
            and row["bid_qty"] >= 0 and row["ask_qty"] >= 0)


def _valid_event(event):
    if type(event.get("event_time_ns")) is not int or not isinstance(event.get("session_id"), str):
        return False
    if event.get("kind") == "quote":
        return _valid_quote(event)
    return (event.get("kind") == "trade" and type(event.get("price_tick")) is int
            and type(event.get("qty")) is int and event["qty"] > 0)


def _snapshot_state(candidates):
    state = None
    for snapshot in candidates:
        if not _valid_quote(snapshot) or not isinstance(snapshot.get("session_id"), str):
            return None
        candidate = (snapshot["bid_tick"], snapshot["ask_tick"], snapshot["bid_qty"],
                     snapshot["ask_qty"], snapshot["session_id"])
        if state is not None and candidate != state:
            return None
        state = candidate
    return state


def solve(events, snapshots, decision_time_ns):
    by_seq = {}
    duplicate_count = 0
    unorderable_event = False
    for event in events:
        if not isinstance(event, dict):
            unorderable_event = True
            continue
        receive = event.get("recv_time_ns")
        event_decision = event.get("decision_time_ns")
        if ((type(receive) is int and receive > decision_time_ns)
                or (type(event_decision) is int and event_decision > decision_time_ns)):
            continue
        seq = event.get("seq")
        if type(receive) is not int or type(event_decision) is not int or type(seq) is not int:
            unorderable_event = True
            continue

        variants = by_seq.setdefault(seq, [])
        candidate = (_valid_event(event), event)
        if candidate in variants:
            duplicate_count += 1
        else:
            variants.append(candidate)

    quantities = dict.fromkeys(("buy", "sell", "unknown"), 0)
    counts = quantities.copy()
    sessions = set()
    last_seq = None
    quote = None
    replay_status = "complete"

    def result(reason, *, status="abstain", label="abstain"):
        buy, sell, unknown = quantities["buy"], quantities["sell"], quantities["unknown"]
        total = buy + sell + unknown
        imbalance = buy - sell
        return {
            "status": status,
            "reason": reason,
            "duplicate_count": duplicate_count,
            "last_seq": last_seq,
            "sessions": sorted(sessions),
            "label": label,
            "buy_qty": buy,
            "sell_qty": sell,
            "unknown_qty": unknown,
            "total_qty": total,
            "buy_trades": counts["buy"],
            "sell_trades": counts["sell"],
            "unknown_trades": counts["unknown"],
            "signed_imbalance_qty": imbalance,
            "unknown_share_ppm": unknown * 1_000_000 // total if total else 0,
            "classification_bias_range_qty": [imbalance - unknown, imbalance + unknown],
        }

    if any(len(variants) > 1 for variants in by_seq.values()):
        return result("conflicting_duplicate")
    if unorderable_event:
        return result("invalid_transition")

    snapshots_by_seq = {}
    for snapshot in snapshots:
        if isinstance(snapshot, dict) and type(snapshot.get("snapshot_seq")) is int:
            snapshots_by_seq.setdefault(snapshot["snapshot_seq"], []).append(snapshot)

    for seq in sorted(by_seq):
        if last_seq is not None and seq != last_seq + 1:
            candidates = snapshots_by_seq.get(seq - 1)
            if not candidates:
                return result("unrecovered_gap")
            state = _snapshot_state(candidates)
            if state is None:
                return result("invalid_transition")
            bid, ask, _, _, snapshot_session = state
            quote = (bid, ask)
            sessions.add(snapshot_session)
            last_seq = seq - 1
            replay_status = "recovered"

        valid, event = by_seq[seq][0]
        if not valid:
            return result("invalid_transition")
        if event["kind"] == "quote":
            quote = (event["bid_tick"], event["ask_tick"])
        else:
            direction = "unknown"
            if quote is not None:
                bid, ask = quote
                if bid < ask:
                    if event["price_tick"] == ask:
                        direction = "buy"
                    elif event["price_tick"] == bid:
                        direction = "sell"
            quantities[direction] += event["qty"]
            counts[direction] += 1
        last_seq = seq
        sessions.add(event["session_id"])

    if counts["unknown"]:
        return result("unknown_aggressor_direction", status=replay_status)
    if not (counts["buy"] or counts["sell"]):
        return result("no_trades", status=replay_status)
    return result("all_trades_classified", status=replay_status, label="classified")
