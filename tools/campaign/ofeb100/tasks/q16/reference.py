TICK_CENTS = 1250


def _short(reason):
    return {"status": "abstain", "reason": reason, "disposition": "abstain"}


def _levels_lots(raw):
    if not isinstance(raw, list):
        return None
    out = []
    for lot in raw:
        p, q = lot.get("price_tick"), lot.get("qty")
        if not isinstance(p, int) or isinstance(p, bool) or not isinstance(q, int) or isinstance(q, bool) or q <= 0:
            return None
        out.append([p, q])
    return out


def solve(events, snapshots, decision_time_ns, mark_tick, max_size_contracts, risk_budget_cents, commission_cents_per_contract_side, slippage_ticks):
    # Age filtering is deliberately scoped to market observations.  Fills,
    # acknowledgements, and emergency controls are authoritative reports and
    # remain eligible even when received after the decision horizon.
    eligible = []
    for e in events:
        kind = e.get("kind")
        if e.get("decision_time_ns", decision_time_ns) > decision_time_ns:
            continue
        if kind == "market_observation" and e.get("recv_time_ns", 10**30) > decision_time_ns:
            continue
        eligible.append(e)
    if not eligible:
        return _short("no_data")
    # Observations inform a separate mark stream; they are not ledger
    # sequence members and therefore cannot create an execution gap.
    ledger_events = [e for e in eligible if e.get("kind") != "market_observation"]
    if not ledger_events:
        return _short("no_data")
    by_seq = {}
    duplicate_count = 0
    sessions = set()
    for e in ledger_events:
        seq = e.get("seq")
        if not isinstance(seq, int) or isinstance(seq, bool) or not isinstance(e.get("session_id"), str):
            return _short("invalid_transition")
        if seq in by_seq:
            if by_seq[seq] != e:
                return _short("conflicting_duplicate")
            duplicate_count += 1
        else:
            by_seq[seq] = e
        sessions.add(e["session_id"])
    ordered = sorted(by_seq.values(), key=lambda e: e["seq"])
    snap_by_seq = {s.get("snapshot_seq"): s for s in snapshots}
    thesis = None
    lots = []
    gross_realized = commission = slippage = realized_commission = 0
    partial_exit_count = 0
    cancellation_count = 0
    active_inhibits = set()
    fill_ids = set()
    recovered = False
    last_seq = None

    def restore(snap):
        nonlocal thesis, lots, gross_realized, commission, slippage, realized_commission, partial_exit_count, fill_ids, recovered
        if not isinstance(snap.get("session_id"), str) or snap.get("campaign_side") not in ("long", "short"):
            return False
        if not isinstance(snap.get("stop_tick"), int) or not isinstance(snap.get("gross_realized_cents"), int):
            return False
        if not isinstance(snap.get("commission_cents"), int) or not isinstance(snap.get("slippage_cents"), int):
            return False
        if not isinstance(snap.get("partial_exit_count"), int) or snap["partial_exit_count"] < 0:
            return False
        restored_lots = _levels_lots(snap.get("lots"))
        if restored_lots is None or not isinstance(snap.get("fill_ids"), list) or not all(isinstance(x, str) for x in snap["fill_ids"]):
            return False
        thesis = {"side": snap["campaign_side"], "stop": snap["stop_tick"]}
        lots = restored_lots
        gross_realized = snap["gross_realized_cents"]
        commission = snap["commission_cents"]
        slippage = 0
        realized_commission = commission - sum(q for _, q in restored_lots) * commission_cents_per_contract_side
        if realized_commission < 0:
            return False
        partial_exit_count = snap["partial_exit_count"]
        fill_ids = set(snap["fill_ids"])
        sessions.add(snap["session_id"])
        recovered = True
        return True

    def risk():
        if thesis is None or not lots:
            return 0
        direction = 1 if thesis["side"] == "long" else -1
        stop_loss_ticks = sum(max(0, direction * (p - thesis["stop"])) * q for p, q in lots)
        qty = sum(q for _, q in lots)
        return stop_loss_ticks * TICK_CENTS + qty * (commission_cents_per_contract_side + slippage_ticks * TICK_CENTS)

    def output(status):
        qty = sum(q for _, q in lots)
        direction = 1 if thesis["side"] == "long" else -1
        exposure = sum(abs(p * q) for p, q in lots)
        entry_sum = sum(p * q for p, q in lots)
        unreal = sum(direction * (mark_tick - p) * q * TICK_CENTS for p, q in lots)
        r = risk()
        return {"status": status, "reason": "complete", "disposition": "active" if qty else "flat",
                "position_state": "active" if qty else "flat", "duplicate_count": duplicate_count,
                "last_seq": last_seq, "session_count": len(sessions), "campaign_side": thesis["side"],
                "stop_tick": thesis["stop"], "aggregate_exposure_contracts": qty,
                "gross_exposure_tick_contracts": exposure, "average_entry_tick_floor": entry_sum // qty if qty else 0,
                "gross_realized_cents": gross_realized, "net_realized_cents": gross_realized - realized_commission - slippage,
                "unrealized_gross_cents": unreal, "commission_cents": commission, "slippage_cents": slippage,
                "remaining_position_risk_cents": r, "partial_exit_count": partial_exit_count,
                "cancellation_count": cancellation_count}

    for e in ordered:
        seq = e["seq"]
        if last_seq is None and seq != 1:
            snap = snap_by_seq.get(seq - 1)
            if snap is None or not restore(snap):
                return _short("unrecovered_gap")
            last_seq = seq - 1
        if last_seq is not None and seq != last_seq + 1:
            snap = snap_by_seq.get(seq - 1)
            if snap is None or not restore(snap):
                return _short("unrecovered_gap")
            last_seq = seq - 1
        kind = e.get("kind")
        if kind == "market_observation":
            # Fresh observations are intentionally non-authoritative for this
            # accountant; stale ones were removed before sequence handling.
            last_seq = seq
            continue
        if kind == "campaign_open":
            if thesis is not None or e.get("campaign_side") not in ("long", "short") or not isinstance(e.get("stop_tick"), int):
                return _short("invalid_transition")
            thesis = {"side": e["campaign_side"], "stop": e["stop_tick"]}
        elif kind in ("entry_fill", "scale_in", "partial_exit"):
            if thesis is None or not isinstance(e.get("fill_id"), str) or e.get("side") not in ("buy", "sell"):
                return _short("invalid_transition")
            p, q = e.get("price_tick"), e.get("qty")
            if not isinstance(p, int) or isinstance(p, bool) or not isinstance(q, int) or isinstance(q, bool) or q <= 0:
                return _short("invalid_transition")
            if e["fill_id"] in fill_ids:
                return _short("duplicate_fill")
            direction = 1 if thesis["side"] == "long" else -1
            entry_side = "buy" if direction == 1 else "sell"
            exit_side = "sell" if direction == 1 else "buy"
            qty_now = sum(x[1] for x in lots)
            fee = q * commission_cents_per_contract_side
            if kind in ("entry_fill", "scale_in"):
                if e["side"] != entry_side:
                    return _short("invalid_transition")
                if kind == "entry_fill" and qty_now != 0:
                    return _short("invalid_transition")
                if kind == "scale_in" and qty_now == 0:
                    return _short("invalid_transition")
                if qty_now + q > max_size_contracts:
                    return _short("unauthorized_size_increase")
                lots.append([p, q])
            else:
                if e["side"] != exit_side:
                    return _short("invalid_transition")
                if q > qty_now:
                    return _short("unintended_reversal")
                remaining = q
                while remaining:
                    lp, lq = lots[0]
                    take = min(remaining, lq)
                    gross_realized += direction * (p - lp) * take * TICK_CENTS
                    realized_commission += take * commission_cents_per_contract_side
                    lq -= take
                    remaining -= take
                    if lq:
                        lots[0][1] = lq
                    else:
                        lots.pop(0)
                partial_exit_count += 1
            commission += fee
            if kind == "partial_exit":
                realized_commission += fee
            fill_ids.add(e["fill_id"])
        elif kind == "stop_update":
            if thesis is None or not isinstance(e.get("stop_tick"), int):
                return _short("invalid_transition")
            thesis["stop"] = e["stop_tick"]
        elif kind == "cancel_ack":
            if not isinstance(e.get("order_id"), str):
                return _short("invalid_transition")
            cancellation_count += 1
        elif kind == "emergency_inhibit":
            if not isinstance(e.get("control_id"), str):
                return _short("invalid_transition")
            active_inhibits.add(e["control_id"])
        elif kind == "emergency_release":
            if not isinstance(e.get("control_id"), str) or not active_inhibits:
                return _short("invalid_transition")
            active_inhibits.discard(e["control_id"])
        else:
            return _short("invalid_transition")
        last_seq = seq
        if lots and risk() > risk_budget_cents:
            return _short("risk_budget_violation")
    if thesis is None:
        return _short("no_campaign")
    if active_inhibits:
        return _short("emergency_inhibited")
    return output("recovered" if recovered else "complete")
