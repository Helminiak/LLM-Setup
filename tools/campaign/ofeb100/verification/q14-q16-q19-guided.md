# Guided correction for q14, q16 and q19

The attack IDs below come from the three challenge reports. The case names point to the assertions that distinguish the reported behavior. Existing cases and expected values were preserved. The witness archive and original challenger modules were absent from this copy. The added cases use the supplied fixtures where available and reconstruct the remaining inputs from the attack descriptions. Acceptance under A7 still requires independent replay and a fresh challenge.

Local probes of reconstructed variants confirmed the breach reasons, control-ID matching, short and recovery cost accounting, overfill rejection, pending acknowledgement gates, late snapshot selection, and durable-send gates. The q19 grader also accepted a probe using `math`, `bisect`, `collections.namedtuple`, `typing.NamedTuple`, and `dataclasses`. The q14 and q16 graders retain the subprocess isolation limitation identified in the reports.

## Supervisor rulings pending owner confirmation

- **D1, q14.** A breach established before a later unrecovered gap or unknown aggressor keeps the thesis invalidated. The result retains the first trigger and records which condition ended processing. An unavailable later observation cannot restore a breached thesis.
- **D2, q19.** An unresolved durable send blocks every new entry or reduction until the journal accounts for it. A different requested ID sees `unknown_state` with null ledger fields. A retry of the same ID remains blocked under existing precedence. Unreconciled exposure makes further sends unsafe.

## q14

| Attack | Case |
|---|---|
| I1 | `over_cancel_is_invalid` |
| I2 | `second_thesis_is_invalid` |
| I3 | `unrecovered_gap` and `conflicting_replay` now assert the exact abstention result |
| I4 | `older_snapshot_cannot_bridge_gap` |
| I5 | `book_before_thesis_is_invalid`, `trade_before_thesis_is_invalid` |
| I6 | `snapshot_with_negative_adverse_is_ineligible` |
| I7 | `cancel_with_invalid_side_is_invalid` |
| I8 | `zero_quantity_trade_is_invalid` |
| R1, R2 | `long_adverse_price_exact_boundary` |
| R4 | `first_flow_breach_survives_later_support` |
| R5 | `first_breach_survives_snapshot_recovery` |
| R6 | `snapshot_adverse_survives_favorable_print` |
| R7 | `opposite_book_does_not_provide_exit_liquidity` |
| D1 | `cross_session_sequence_reuse_conflicts` |
| D2 | `trade_quantity_conflict_is_invalid` |
| D3 | `trade_price_only_conflict_is_invalid` |
| D4, D5 | `nonadjacent_replays_count_each_duplicate` |
| F1 | `unknown_long_aggressor_abstains` |
| F2 | `missing_aggressor_is_invalid`, `null_aggressor_is_invalid` |
| F3 | `missing_receive_time_excludes_trade` |
| F4 | `later_event_horizon_excludes_visible_trade` |
| S1 | `short_adverse_price_exact_boundary` |
| S3 | `short_holds_with_opposing_flow_offset` |
| S4 | `short_adverse_flow_exact_boundary` |
| P1 | `breach_retained_before_unrecovered_gap`, `breach_retained_before_unknown_aggressor` require the D1 reason and preserved trigger |
| P2 | `price_outranks_insufficient_liquidity` |

## q16

| Attack | Case |
|---|---|
| Reference defect | `mismatched_release_leaves_inhibit_active`, `releasing_one_id_leaves_other_inhibit_active` |
| Z2 | `short_entry_obeys_position_cap` |
| Z3 | `scale_after_exit_checks_aggregate_size` |
| Z4 | `recovered_position_counts_toward_scale_limit` |
| Z5 | `zero_size_limit_blocks_entry` |
| K1 | `stop_widening_exceeds_risk_budget` |
| K3 | `short_stop_distance_counts_toward_budget` |
| K4 | `profitable_stop_does_not_offset_exit_costs` |
| K5 | `recovered_active_state_must_fit_risk_budget` |
| K6 | `recovered_partial_exit_leaves_risk_above_zero_budget` |
| V1 | `oversized_short_exit_cannot_reverse` |
| V2 | `exit_while_flat_cannot_create_position` |
| V3 | `wrong_side_short_entry_is_invalid`, `wrong_side_short_scale_is_invalid` |
| V4 | `wrong_side_long_scale_is_invalid` |
| V5 | `wrong_side_short_exit_is_invalid` |
| V6 | `missing_fill_side_is_invalid` |
| L1–L4 | `short_fifo_exits_span_lots_and_charge_fees_once` |
| F2 | `missing_start_is_unrecovered_gap` |
| F3 | `older_snapshot_cannot_bridge_ledger_gap` |
| F4 | `late_exit_remains_authoritative` |
| F5 | `late_matching_emergency_release_is_authoritative`, `release_without_inhibit_is_invalid` |
| F6 | `repeated_inhibit_does_not_toggle_off`, `repeated_inhibit_id_requires_only_one_matching_release` |
| F7 | `future_event_decision_horizon_excludes_fill` |
| F8 | **BLOCKED.** What observable effect should market observations have? They are excluded from ledger sequence continuity and the mark is supplied separately. Removing their age filter leaves the same output. |
| D1 | `repeated_exit_id_is_invalid` |
| D2 | `snapshot_fill_id_remains_used` |
| D3 | `non_fill_sequence_conflict_is_invalid` |
| D4 | `identical_cancel_ack_is_counted_once` |
| D5 | `price_only_fill_conflict_is_invalid` |
| C1, C4, C5 | `short_fifo_exits_span_lots_and_charge_fees_once` |
| C6, C8 | `recovery_separates_closed_and_open_commission` |
| C7 | `flattening_exit_charges_exit_commission` |
| P1 | `duplicate_fill_precedes_oversize` |
| P2 | `ledger_invalidity_precedes_emergency_inhibit` |

## q19

| Attack | Case |
|---|---|
| I2 | `conflicting_visible_delta_copies_are_unknown` |
| I3 | `duplicate_ack_of_working_order_is_unknown`, `cancel_ack_without_pending_cancel_is_unknown` |
| I4 | `submit_reusing_outstanding_order_id_is_unknown`, `submit_reusing_snapshot_intent_is_unknown` |
| I5 | `current_epoch_snapshot_before_connect_is_ineligible` |
| I6 | `disconnected_newest_epoch_blocks_fallback` |
| Z1 | `sell_entry_exceeds_aggregate_cap` |
| Z2 | `aggregate_cap_counts_every_working_order` |
| Z3 | `flat_position_still_obeys_capacity` |
| Z4 | `zero_capacity_blocks_new_entry` |
| Z5 | `opposite_pending_ack_inhibits_otherwise_safe_reduce`, `opposite_pending_ack_inhibits_entry` |
| Z6 | `pending_ack_inhibits_otherwise_safe_reduce` |
| D1, D4 | `execution_id_reused_on_another_order_is_unknown` |
| D5 | `unresolved_send_blocks_otherwise_safe_reduce` |
| D6 | `older_unresolved_send_blocks_after_newer_send_reconciles` |
| D2 ruling | `unreconciled_durable_send_blocks_new_intent`, with `accounted_durable_sends_leave_capacity_available` as the positive control |
| V1 | `same_side_reduce_is_reversal_risk` |
| V3 | `opposing_working_leaves_block_entry_while_position_aligned` |
| V4 | `sell_entry_against_long_position` |
| L1, L2 | `fill_above_working_leaves_is_unknown` |
| L3 | `synthetic_fill_before_ack_is_unknown` |
| L4 | `equal_leaves_reduce_ack_is_unknown` |
| L5 | `cancel_ack_without_pending_cancel_is_unknown` |
| R1 | `late_lower_sequence_snapshot_cannot_overwrite_position` |
| R3 | `capacity_uses_authoritative_not_smaller_local_position` |
| F1 | `fresh_journal_does_not_refresh_stale_watermark` |
| F3 | `disconnect_wins_source_time_tie_when_listed_first` |
| F4 | `prior_epoch_watermark_leaves_current_epoch_stale` |
| P2 | `reversal_precedes_size_limit` |
| P3 | `stale_state_precedes_duplicate_intent` |
