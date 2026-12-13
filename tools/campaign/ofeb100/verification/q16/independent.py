"""Independent implementation of the synthetic campaign ledger."""

from collections import deque
from json import dumps


_TICK_CENTS = 1250


def _abstain(reason):
    return {"status": "abstain", "reason": reason, "disposition": "abstain"}


def _integer_fields(record, *names):
    return all(type(record.get(name)) is int for name in names)


def _same_record(left, right):
    return dumps(left, sort_keys=True) == dumps(right, sort_keys=True)


class _Campaign:
    def __init__(self, side, stop, exit_cost):
        self.side = side
        self.direction = 1 if side == "long" else -1
        self.stop = stop
        self.exit_cost = exit_cost
        self.lots = deque()
        self.size = 0
        self.risk = 0
        self.gross = 0
        self.commission = 0
        self.slippage = 0
        self.exit_count = 0

    def _lot_risk(self, price, qty):
        loss_per_contract = max(0, self.direction * (price - self.stop) * _TICK_CENTS)
        return (loss_per_contract + self.exit_cost) * qty

    def add(self, price, qty):
        self.lots.append((price, qty))
        self.size += qty
        self.risk += self._lot_risk(price, qty)

    def exit(self, price, qty):
        remaining = qty
        while remaining:
            lot_price, lot_qty = self.lots[0]
            matched = min(remaining, lot_qty)
            self.gross += self.direction * (price - lot_price) * matched * _TICK_CENTS
            self.risk -= self._lot_risk(lot_price, matched)
            if matched == lot_qty:
                self.lots.popleft()
            else:
                self.lots[0] = (lot_price, lot_qty - matched)
            remaining -= matched
        self.size -= qty
        self.exit_count += 1

    def update_stop(self, stop):
        self.stop = stop
        self.risk = sum(self._lot_risk(price, qty) for price, qty in self.lots)


def _restore(snapshot, exit_cost):
    side = snapshot.get("campaign_side")
    ledger_fields = ("gross_realized_cents", "commission_cents", "slippage_cents", "partial_exit_count")
    if (
        side not in ("long", "short")
        or not isinstance(snapshot.get("session_id"), str)
        or not _integer_fields(snapshot, "stop_tick", *ledger_fields)
        or any(snapshot[field] < 0 for field in ledger_fields[1:])
    ):
        raise ValueError("invalid snapshot ledger")
    rows, fill_ids = snapshot.get("lots"), snapshot.get("fill_ids")
    if (
        not isinstance(rows, list) or not isinstance(fill_ids, list)
        or not all(isinstance(fill_id, str) for fill_id in fill_ids)
        or len(set(fill_ids)) != len(fill_ids)
    ):
        raise ValueError("invalid snapshot lots or fill IDs")

    campaign = _Campaign(side, snapshot["stop_tick"], exit_cost)
    campaign.gross, campaign.commission, campaign.slippage, campaign.exit_count = (
        snapshot[field] for field in ledger_fields
    )
    for row in rows:
        if (
            not isinstance(row, dict)
            or not _integer_fields(row, "price_tick", "qty")
            or row["qty"] <= 0
        ):
            raise ValueError("invalid snapshot lot")
        campaign.add(row["price_tick"], row["qty"])
    return campaign


def solve(
    events, snapshots, decision_time_ns, mark_tick, max_size_contracts, risk_budget_cents,
    commission_cents_per_contract_side, slippage_ticks,
):
    nonnegative = (
        max_size_contracts, risk_budget_cents, commission_cents_per_contract_side, slippage_ticks
    )
    if (
        type(decision_time_ns) is not int or type(mark_tick) is not int
        or any(type(value) is not int or value < 0 for value in nonnegative)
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

    slippage_per_contract = slippage_ticks * _TICK_CENTS
    exit_cost = commission_cents_per_contract_side + slippage_per_contract
    campaign = None
    seen_fills = set()
    sessions = {event["session_id"] for event in unique.values()}
    previous = 0
    recovered = False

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
                restored = _restore(snapshot, exit_cost)
            except ValueError:
                return _abstain("invalid_transition")
            if campaign is not None and campaign.side != restored.side:
                return _abstain("invalid_transition")
            if restored.size > max_size_contracts:
                return _abstain("unauthorized_size_increase")
            if restored.size and restored.risk > risk_budget_cents:
                return _abstain("risk_budget_violation")
            campaign = restored
            seen_fills.update(snapshot["fill_ids"])
            sessions.add(snapshot["session_id"])
            recovered = True

        previous = seq
        kind = event.get("kind")
        if kind == "campaign_open":
            side = event.get("campaign_side")
            if (
                campaign is not None or side not in ("long", "short")
                or not _integer_fields(event, "stop_tick")
            ):
                return _abstain("invalid_transition")
            campaign = _Campaign(side, event["stop_tick"], exit_cost)
            continue

        if kind not in ("entry_fill", "scale_in", "partial_exit", "stop_update"):
            return _abstain("invalid_transition")
        if campaign is None:
            return _abstain("no_campaign")
        if kind == "stop_update":
            if not _integer_fields(event, "stop_tick"):
                return _abstain("invalid_transition")
            campaign.update_stop(event["stop_tick"])
        else:
            fill_id, side = event.get("fill_id"), event.get("side")
            if (
                not isinstance(fill_id, str) or side not in ("buy", "sell")
                or not _integer_fields(event, "price_tick", "qty") or event["qty"] <= 0
            ):
                return _abstain("invalid_transition")
            if fill_id in seen_fills:
                return _abstain("duplicate_fill")
            entry_side, exit_side = ("buy", "sell") if campaign.direction == 1 else ("sell", "buy")
            is_exit = kind == "partial_exit"
            expected_side = exit_side if is_exit else entry_side
            if side != expected_side:
                return _abstain("invalid_transition")
            price, qty = event["price_tick"], event["qty"]

            if is_exit:
                if qty > campaign.size:
                    return _abstain("unintended_reversal")
                campaign.exit(price, qty)
            else:
                if (
                    (kind == "entry_fill" and campaign.size)
                    or (kind == "scale_in" and not campaign.size)
                ):
                    return _abstain("invalid_transition")
                if campaign.size + qty > max_size_contracts:
                    return _abstain("unauthorized_size_increase")
                campaign.add(price, qty)
            seen_fills.add(fill_id)
            campaign.commission += commission_cents_per_contract_side * qty
            campaign.slippage += slippage_per_contract * qty
        if campaign.size and campaign.risk > risk_budget_cents:
            return _abstain("risk_budget_violation")

    position = "active" if campaign.size else "flat"
    tick_contracts = sum(price * qty for price, qty in campaign.lots)
    return {
        "status": "recovered" if recovered else "complete",
        "reason": "complete",
        "disposition": position,
        "position_state": position,
        "duplicate_count": duplicates,
        "last_seq": previous,
        "session_count": len(sessions),
        "campaign_side": campaign.side,
        "stop_tick": campaign.stop,
        "aggregate_exposure_contracts": campaign.size,
        "gross_exposure_tick_contracts": abs(tick_contracts),
        "average_entry_tick_floor": tick_contracts // campaign.size if campaign.size else 0,
        "gross_realized_cents": campaign.gross,
        "net_realized_cents": campaign.gross - campaign.commission - campaign.slippage,
        "unrealized_gross_cents": (
            campaign.direction * (mark_tick * campaign.size - tick_contracts) * _TICK_CENTS
        ),
        "commission_cents": campaign.commission,
        "slippage_cents": campaign.slippage,
        "remaining_position_risk_cents": campaign.risk,
        "partial_exit_count": campaign.exit_count,
    }
