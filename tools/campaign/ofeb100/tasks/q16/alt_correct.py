TICK_CENTS = 1250


def solve(events, snapshots, decision_time_ns, mark_tick, max_size_contracts, risk_budget_cents, commission_cents_per_contract_side, slippage_ticks):
    # Only market observations are age-filtered.  Execution reports and
    # emergency controls remain authoritative after a late receive.
    data = []
    for e in events:
        if e.get("decision_time_ns", decision_time_ns) > decision_time_ns:
            continue
        if e.get("kind") == "market_observation" and e.get("recv_time_ns", 10**30) > decision_time_ns:
            continue
        if e.get("kind") != "market_observation":
            data.append(e)
    if not data:
        return {"status": "abstain", "reason": "no_data", "disposition": "abstain"}
    uniq, dup, sessions = {}, 0, set()
    for e in data:
        if not isinstance(e.get("seq"), int) or isinstance(e.get("seq"), bool) or not isinstance(e.get("session_id"), str):
            return {"status": "abstain", "reason": "invalid_transition", "disposition": "abstain"}
        if e["seq"] in uniq:
            if uniq[e["seq"]] != e:
                return {"status": "abstain", "reason": "conflicting_duplicate", "disposition": "abstain"}
            dup += 1
        else:
            uniq[e["seq"]] = e
        sessions.add(e["session_id"])
    campaign = None
    lots = []
    gross = total_commission = realized_commission = 0
    partials = 0
    cancellations = 0
    holds = set()
    fill_ids = set()
    recovered = False
    last = None
    snaps = {s.get("snapshot_seq"): s for s in snapshots}

    def bad(reason):
        return {"status": "abstain", "reason": reason, "disposition": "abstain"}

    def qty():
        return sum(q for _, q in lots)

    def risk():
        if campaign is None or not lots:
            return 0
        d = 1 if campaign["side"] == "long" else -1
        stop_loss = sum(max(0, d * (p - campaign["stop"])) * q * TICK_CENTS for p, q in lots)
        return stop_loss + qty() * (commission_cents_per_contract_side + slippage_ticks * TICK_CENTS)

    def restore(s):
        nonlocal campaign, lots, gross, total_commission, realized_commission, partials, fill_ids, recovered
        if (not isinstance(s, dict) or not isinstance(s.get("session_id"), str)
                or s.get("campaign_side") not in ("long", "short") or not isinstance(s.get("stop_tick"), int)
                or not isinstance(s.get("gross_realized_cents"), int) or not isinstance(s.get("commission_cents"), int)
                or not isinstance(s.get("slippage_cents"), int) or not isinstance(s.get("partial_exit_count"), int)
                or s["partial_exit_count"] < 0 or not isinstance(s.get("lots"), list)
                or not isinstance(s.get("fill_ids"), list) or not all(isinstance(x, str) for x in s["fill_ids"])):
            return False
        rebuilt = []
        for lot in s["lots"]:
            p, q = lot.get("price_tick"), lot.get("qty")
            if not isinstance(p, int) or isinstance(p, bool) or not isinstance(q, int) or isinstance(q, bool) or q <= 0:
                return False
            rebuilt.append([p, q])
        campaign, lots = {"side": s["campaign_side"], "stop": s["stop_tick"]}, rebuilt
        gross, total_commission = s["gross_realized_cents"], s["commission_cents"]
        realized_commission = total_commission - qty() * commission_cents_per_contract_side
        if realized_commission < 0:
            return False
        partials, fill_ids = s["partial_exit_count"], set(s["fill_ids"])
        sessions.add(s["session_id"])
        recovered = True
        return True

    def output(status):
        d = 1 if campaign["side"] == "long" else -1
        n = qty()
        return {"status": status, "reason": "complete", "disposition": "active" if n else "flat",
                "position_state": "active" if n else "flat", "duplicate_count": dup, "last_seq": last,
                "session_count": len(sessions), "campaign_side": campaign["side"], "stop_tick": campaign["stop"],
                "aggregate_exposure_contracts": n, "gross_exposure_tick_contracts": sum(abs(p * q) for p, q in lots),
                "average_entry_tick_floor": sum(p * q for p, q in lots) // n if n else 0,
                "gross_realized_cents": gross, "net_realized_cents": gross - realized_commission,
                "unrealized_gross_cents": sum(d * (mark_tick - p) * q * TICK_CENTS for p, q in lots),
                "commission_cents": total_commission, "slippage_cents": 0,
                "remaining_position_risk_cents": risk(), "partial_exit_count": partials,
                "cancellation_count": cancellations}

    for e in sorted(uniq.values(), key=lambda x: x["seq"]):
        seq = e["seq"]
        if last is None and seq != 1:
            if not restore(snaps.get(seq - 1)):
                return bad("unrecovered_gap")
            last = seq - 1
        elif last is not None and seq != last + 1:
            if not restore(snaps.get(seq - 1)):
                return bad("unrecovered_gap")
            last = seq - 1
        kind = e.get("kind")
        if kind == "campaign_open":
            if campaign is not None or e.get("campaign_side") not in ("long", "short") or not isinstance(e.get("stop_tick"), int):
                return bad("invalid_transition")
            campaign = {"side": e["campaign_side"], "stop": e["stop_tick"]}
        elif kind in ("entry_fill", "scale_in", "partial_exit"):
            p, q = e.get("price_tick"), e.get("qty")
            if (campaign is None or not isinstance(e.get("fill_id"), str) or e.get("side") not in ("buy", "sell")
                    or not isinstance(p, int) or isinstance(p, bool) or not isinstance(q, int) or isinstance(q, bool) or q <= 0):
                return bad("invalid_transition")
            if e["fill_id"] in fill_ids:
                return bad("duplicate_fill")
            d = 1 if campaign["side"] == "long" else -1
            entry_side, exit_side = ("buy", "sell") if d == 1 else ("sell", "buy")
            current = qty()
            fee = q * commission_cents_per_contract_side
            if kind in ("entry_fill", "scale_in"):
                if e["side"] != entry_side or (kind == "entry_fill" and current) or (kind == "scale_in" and not current):
                    return bad("invalid_transition")
                if current + q > max_size_contracts:
                    return bad("unauthorized_size_increase")
                lots.append([p, q])
            else:
                if e["side"] != exit_side:
                    return bad("invalid_transition")
                if q > current:
                    return bad("unintended_reversal")
                remaining = q
                while remaining:
                    lp, lq = lots[0]
                    take = min(remaining, lq)
                    gross += d * (p - lp) * take * TICK_CENTS
                    realized_commission += take * commission_cents_per_contract_side
                    remaining -= take
                    if take == lq:
                        lots.pop(0)
                    else:
                        lots[0][1] -= take
                realized_commission += fee
                partials += 1
            total_commission += fee
            fill_ids.add(e["fill_id"])
        elif kind == "stop_update":
            if campaign is None or not isinstance(e.get("stop_tick"), int):
                return bad("invalid_transition")
            campaign["stop"] = e["stop_tick"]
        elif kind == "cancel_ack":
            if not isinstance(e.get("order_id"), str):
                return bad("invalid_transition")
            cancellations += 1
        elif kind in ("emergency_inhibit", "emergency_release"):
            control = e.get("control_id")
            if not isinstance(control, str):
                return bad("invalid_transition")
            if kind == "emergency_inhibit":
                holds.add(control)
            elif holds:
                holds.discard(control)
            else:
                return bad("invalid_transition")
        else:
            return bad("invalid_transition")
        last = seq
        if lots and risk() > risk_budget_cents:
            return bad("risk_budget_violation")
    if campaign is None:
        return bad("no_campaign")
    if holds:
        return bad("emergency_inhibited")
    return output("recovered" if recovered else "complete")
