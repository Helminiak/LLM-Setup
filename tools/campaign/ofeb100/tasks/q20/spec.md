# Q20 — Flow42/NinjaTrader closed-loop signal, execution, and risk control

## Provenance

[OWNER] EVIDENCE-REGISTER.md §2 Q20 identifies a CUSTOM controller. E02
(evidence/flow_engine.py lines 134–140 and 538–545) emits a timestamped directional
signal with evidence. We reuse its point-in-time signal boundary. The fixture adapter
supplies a proposed target and stop. Only the ledger can authorize an order or book a fill.

[VENDOR] E06's published plots are interface context only. E05
(evidence/THEORY_OF_OPERATION.md lines 9–12, recovered indicator strings)
identifies AuctionState, AuctionLocation and AuctionTapeStatus as inputs available
to other tools. E01 (evidence/FLOW42-MATRIX.md, Auction Engine row) records partial
coverage. No detector or 17-state classifier is reproduced.

## Boundaries

[OWNER] All rules below and in task.json define a synthetic one-instrument replay.
The controller adds authorization, FIFO accounting, independent inhibition and
recovery. No callback order, wire encoding, vendor latency or real-money order
routing is specified. There is no inference of broker position from rejected reports.
Session labels do not reset the ledger. The supplied integer tick value controls all
calculations. [EXCHANGE] No exchange constant is graded. [EMPIRICAL] No market
sample or holdout is consumed. [HYPOTHESIS] Signal profitability is untested.

[OWNER] Use event recv_time_ns and decision_time_ns inclusively against the call
decision_time_ns before deduplication. Only signal event_time_ns is compared with
the age cutoff. The exact API, precedence and output fields are in task.json.
Risk-critical, 8192 tokens, 300 s check timeout, 12 s candidate process limit.
Both calls per case are mandatory. Cases store complete expected objects and
mutant failures. Independent challenge remains separate from local validation.

## Objective and contract

The candidate implements the pure-stdlib controller described in `task.json`. It is a quantitative
integration ledger: it reconciles authorized signals with execution reports, preserves partial fills,
enforces deterministic position and risk limits, and inhibits execution during an emergency state.
The platform names and all wire fields are synthetic `[OWNER]` integration semantics, not claims about
Flow42, NinjaTrader, or a broker protocol.

## Safety and causality boundaries

Receive time and the event's controller-decision time are causality gates. Within the admitted
sequence, classify records by kind before checking age. Only `signal` records are subject to the age
limit. A stale signal leaves authorization and the stop unchanged and marks the call
`abstain/stale_event`. Continue reconciling admitted reports against valid authorizations and applying
emergency controls regardless of timestamp. When processing reaches the end, the abstention includes
the resulting ledger and `event_errors`. A fill supported solely by a stale signal appears there with
its reported execution details and the authorization failure.

Duplicate events with the same sequence are counted only when identical. A conflicting same-sequence
event abstains. Sequence gaps require a snapshot immediately before the next event. Recover exact lots,
money, the working order and emergency state from the snapshot. Keep fill IDs from both the preceding
stream and the snapshot. Derive `average_entry_tick_floor` from exact `entry_lots` and use the recovered
`emergency_time_ns` to validate resumption.

## Accounting boundaries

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

The cases exercise: unauthorized size cannot increase, the risk budget is enforced on an active position,
execution replay cannot duplicate, a position cannot reverse without flattening, partial fills reconcile
exactly, position and target limits are deterministic, stale or unknown evidence fails safe, and emergency
inhibition cannot be bypassed. Emergency inhibition takes precedence over signal-limit and reversal checks.
Each emergency stop reapplies inhibition and retains the maximum emergency timestamp for the heartbeat
check. Check both sides of the position limit on signals, fills and snapshot recovery. Check the risk
budget after recovery, fills and stop updates, and on a signal's proposed stop when a position is already
open. A signal while flat is not risk-tested because no position exists: it authorizes any in-limit size
and stop, and a breach is reported only after a fill books the position (the fill is retained in ledger
state before the risk check). Active-position risk is the sum of lot stop risk plus projected commission
and slippage for the remaining position.

## Coverage

Every declared invariant has positive, negative, exact-threshold boundary, and interaction cases in
`cases.json`; the dedicated regression mutants target each invariant. The fixtures also cover long and
short positions, partial and exact fills, a non-integral average entry, realized and mark-based unrealized
P&L, one-time commissions, cancellation racing with a late fill, snapshot reconnect reconciliation, and
emergency recovery.

Coverage map (positive / negative / boundary / interaction):

| invariant | cases |
|---|---|
| no_unauthorized_size_increase | authorized_size_positive / working_order_cannot_be_replaced / second_fill_exceeds_remaining / old_cancel_prevents_late_fill / cancel_nonworking_order_rejected / reject_nonworking_order_flat_rejected / stop_update_while_flat_rejected |
| no_risk_budget_violation | risk_budget_positive / short_stop_risk_exceeds_budget / risk_budget_exact_boundary / risk_checks_continue_after_resume / flat_signal_breach_detected_only_after_fill |
| no_duplicate_execution | partial_execution_reconciliation / nonconsecutive_fill_replay_rejected / duplicate_fill_exact_boundary / snapshot_fill_ids_block_replay |
| no_unintended_reversal | exit_and_slippage_are_charged_once / short_must_flatten_before_long / flatten_exact_boundary / emergency_precedes_in_range_reversal / fill_crosses_zero_rejected / reversal_emergency_interaction |
| partial_fill_correctness | short_partial_exit_preserves_fifo_and_costs / partial_fill_negative / partial_fill_exact_boundary / cancellation_race_blocks_late_fill |
| position_reconciliation | partial_execution_reconciliation / position_reconciliation_gap_negative / older_snapshot_cannot_bridge_gap / midstream_snapshot_replaces_position_and_money / recovery_invalid_lot_price / recovery_invalid_lot_qty |
| deterministic_limits | position_limit_positive / short_target_beyond_limit / short_fill_hits_exact_position_limit_boundary / recovered_fill_cannot_cross_position_limit |
| failsafe_on_stale_or_unknown | old_fill_is_applied / unknown_state_for_nonworking_order_abstains / later_stale_signal_cannot_authorize / stale_signal_keeps_authorized_fill_and_emergency |
| emergency_inhibition | heartbeat_controls_recovery / emergency_inhibits_fill / resume_exact_emergency_boundary / old_second_emergency_after_recovery_and_resume |

## Missing vendor specification

The real platform order lifecycle, reconnect semantics, and broker acknowledgement contract remain
unspecified. They are outside this synthetic owner-defined contract and are not inferred by the grader.
