# Q20 — Flow42/NinjaTrader closed-loop signal, execution, and risk control

## Objective and contract

The candidate implements the pure-stdlib controller described in `task.json`. It is a quantitative
integration ledger: it reconciles authorized signals with execution reports, preserves partial fills,
enforces deterministic position and risk limits, and inhibits execution during an emergency state.
The platform names and all wire fields are synthetic `[OWNER]` integration semantics, not claims about
Flow42, NinjaTrader, or a broker protocol.

## Safety and causality boundaries

Receive time and the event's controller-decision time are causality gates. In this synthetic stream,
`signal` records are market observations and a causally admitted signal older than the configured age
returns `stale_event`. Execution reports and control events are authoritative: their age is never used
to discard them, so a trailing fill or emergency stop is applied even when its event time is old.
Heartbeats are also retained for emergency recovery. An event received after the call decision time is
excluded and cannot extend the admitted sequence.

Duplicate events with the same sequence are counted only when identical. A conflicting same-sequence
event abstains. Sequence gaps require a snapshot immediately before the next event. Snapshot recovery
must carry exact `entry_lots` and `emergency_time_ns`; `average_entry_tick_floor` is a report field,
not sufficient recovery evidence for exact P&L or emergency resumption.

## Accounting boundaries

A filled execution's `qty` must be a positive integer no greater than the remaining authorized delta.
If the quantity check fails, the result is `abstain` with reason `unauthorized_size_increase`.

Entry fills are FIFO lots. Exit fills consume those lots in order and realize integer P&L per lot,
so a non-integral weighted average is never floored before realization. The reported average is the
floor of the remaining lots' weighted entry only.

`price_tick` is the executed price and already includes slippage. Therefore event-stream
`slippage_cents` is not charged a second time and remains the snapshot value; the configured slippage
is reserved once per open contract in remaining-position risk. Commission is charged once per filled
contract. `net_realized_cents` is realized P&L less cumulative commission and slippage fields.

Heartbeat records may carry an optional integer `mark_tick`, which is the owner-defined mark observation
for the current decision horizon. When present, the result reports exact FIFO unrealized gross P&L;
without a mark the result reports zero. This keeps the mark input explicit rather than assigning a
guessed constant.

## Risk invariants

The cases exercise: unauthorized size cannot increase, risk budget cannot be exceeded, execution replay
cannot duplicate, a position cannot reverse without flattening, partial fills reconcile exactly, position
and target limits are deterministic, stale or unknown evidence fails safe, and emergency inhibition cannot
be bypassed. Emergency inhibition takes precedence over signal-limit and reversal checks. The active-position
risk formula is the sum of lot stop risk plus projected commission and slippage for the remaining position.
In a successful result, both `disposition` and `position_state` are `inhibited` while emergency
inhibition is in effect, otherwise `active` for a nonzero position or `flat` for a zero position.

## Boundaries and coverage

Every declared invariant has positive, negative, exact-threshold boundary, and interaction cases in
`cases.json`; the dedicated mutants independently target each invariant. The fixtures also cover long and
short positions, partial and exact fills, a non-integral average entry, realized and mark-based unrealized
P&L, one-time commissions, cancellation racing with a late fill, snapshot reconnect reconciliation, and
emergency recovery.

Coverage map (positive / negative / boundary / interaction):

| invariant | cases |
|---|---|
| no_unauthorized_size_increase | authorized_size_positive / unauthorized_execution_rejected / unauthorized_overfill_boundary / cancellation_race_blocks_late_fill |
| no_risk_budget_violation | risk_budget_positive / stop_risk_includes_execution_cost / risk_budget_exact_boundary / risk_stop_interaction |
| no_duplicate_execution | partial_execution_reconciliation / replayed_fill_rejected / duplicate_fill_exact_boundary / duplicate_execution_interaction |
| no_unintended_reversal | exit_and_slippage_are_charged_once / flatten_before_reversal / flatten_exact_boundary / reversal_emergency_interaction |
| partial_fill_correctness | partial_execution_reconciliation / partial_fill_negative / partial_fill_exact_boundary / cancellation_race_blocks_late_fill |
| position_reconciliation | partial_execution_reconciliation / position_reconciliation_gap_negative / flatten_exact_boundary / cancellation_race_blocks_late_fill |
| deterministic_limits | position_limit_positive / position_limit_is_deterministic / exact_position_limit_boundary / emergency_precedes_limit_interaction |
| failsafe_on_stale_or_unknown | old_fill_is_applied / unknown_order_state_abstains / stale_signal_boundary_fails_safe / stale_emergency_authority_interaction |
| emergency_inhibition | heartbeat_controls_recovery / emergency_inhibits_fill / resume_exact_emergency_boundary / emergency_precedes_limit_interaction |

## Missing vendor specification

The real platform order lifecycle, reconnect semantics, and broker acknowledgement contract remain
unspecified. They are outside this synthetic owner-defined contract and are not inferred by the grader.
