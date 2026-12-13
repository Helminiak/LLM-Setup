# Guided correction results

| Assignment | Existing cases | Added cases | Validator | Report-derived candidates rejected |
| --- | ---: | ---: | --- | ---: |
| q13 | 47 | 20 | VALIDATED | 19/19 |
| q15 | 52 | 31 | VALIDATED | 27/27 |

Both validators passed `INVARIANT MUTANTS`, `CLASS COVERAGE`, `ALT PASS`, and `CHECK PORTABLE`. Replay results agreed on Python 3.9.6 and the challenger's Python 3.14.9. The validator resolves the campaign grader from the selected assignment directory and runs the check from a foreign working directory. All original case entries, fixtures, specs, implementations, and both patched graders were preserved.

On Python 3.14.9, both supplied graders accepted a correct candidate using `collections.namedtuple` and functional `typing.NamedTuple`. The class declaration form of `typing.NamedTuple` still reports `PermissionError`. The reported audit event is `object.__getattr__` in `annotationlib`.

**BLOCKED — exact challenger replay and independent acceptance.** The original mutant modules, combined candidates, and demo JSON files are absent from the bundle. The 5090FE read required escalation and the approval request failed. The table records fresh reproductions of each individually listed survivor using the report descriptions and the existing owner specs. Each reproduction passed every original fixture and was rejected on the listed new fixture or fixtures by the sandboxed grader. `GUIDED.md` gives a q13 count of 33 survivors, while the q13 report names 19 individual survivors from 40 attempts. The report contains no individual IDs or inputs for the remaining difference.

Run `python3 replay_guided_challenges.py` to reproduce the per-attempt checks. The script requires a result mismatch on at least one added case and agreement on every original case. Attempts that share a row have a common witness fixture.

## q13

| Report attempt | New fixture that rejects the reproduction |
| --- | --- |
| B01, S02 | [`trend_age_boundary_one_ns_outside`](q13/fixtures/trend_age_boundary_one_ns_outside.json) |
| S05 | [`null_account_with_qualified_long_signals`](q13/fixtures/null_account_with_qualified_long_signals.json) |
| S06 | [`null_trend_with_fresh_account`](q13/fixtures/null_trend_with_fresh_account.json) |
| S07 | [`short_flow_unknown_volume_spans_vote_boundary`](q13/fixtures/short_flow_unknown_volume_spans_vote_boundary.json) |
| S08 | [`short_flow_boundary_upper_endpoint_minus_three`](q13/fixtures/short_flow_boundary_upper_endpoint_minus_three.json) |
| S10 | [`short_flow_boundary_ambiguous_at_neutral_endpoint`](q13/fixtures/short_flow_boundary_ambiguous_at_neutral_endpoint.json) |
| S11 | [`long_flow_boundary_ambiguous_at_neutral_endpoint`](q13/fixtures/long_flow_boundary_ambiguous_at_neutral_endpoint.json) |
| I02 | [`short_position_with_offsetting_working_buy`](q13/fixtures/short_position_with_offsetting_working_buy.json) |
| I04 | [`one_contract_long_position_blocks_entry`](q13/fixtures/one_contract_long_position_blocks_entry.json), [`one_contract_short_position_blocks_entry`](q13/fixtures/one_contract_short_position_blocks_entry.json) |
| I08 | [`higher_sequence_snapshot_retains_stale_market`](q13/fixtures/higher_sequence_snapshot_retains_stale_market.json) |
| I09 | [`foreign_session_delta_cannot_resolve_conflicting_votes`](q13/fixtures/foreign_session_delta_cannot_resolve_conflicting_votes.json) |
| I10 | [`decision_one_ns_before_session_open`](q13/fixtures/decision_one_ns_before_session_open.json) |
| I11 | [`short_spread_boundary_4_ticks`](q13/fixtures/short_spread_boundary_4_ticks.json), [`short_eight_tick_spread_blocks_entry`](q13/fixtures/short_eight_tick_spread_blocks_entry.json) |
| R01, R02 | [`short_used_risk_exceeds_limit`](q13/fixtures/short_used_risk_exceeds_limit.json) |
| R04 | [`short_risk_boundary_one_cent_below_four_contracts`](q13/fixtures/short_risk_boundary_one_cent_below_four_contracts.json) |
| P03 | [`nonflat_position_precedes_wide_spread`](q13/fixtures/nonflat_position_precedes_wide_spread.json) |
| P07 | [`sequence_gap_precedes_null_account`](q13/fixtures/sequence_gap_precedes_null_account.json) |

## q15

| Report attempt | New fixture that rejects the reproduction |
| --- | --- |
| B01 | [`protection_age_boundary_one_ns_outside`](q15/fixtures/protection_age_boundary_one_ns_outside.json) |
| S03 | [`stale_position_precedes_confirmed_flat`](q15/fixtures/stale_position_precedes_confirmed_flat.json) |
| S04 | [`snapshot_null_position_with_empty_protection`](q15/fixtures/snapshot_null_position_with_empty_protection.json) |
| S05 | [`snapshot_null_market_with_open_short`](q15/fixtures/snapshot_null_market_with_open_short.json) |
| S07 | [`replay_replaces_short_market_with_null`](q15/fixtures/replay_replaces_short_market_with_null.json), [`replay_replaces_short_position_with_null`](q15/fixtures/replay_replaces_short_position_with_null.json) |
| B04 | [`short_stop_touch_precedes_unreachable_budget`](q15/fixtures/short_stop_touch_precedes_unreachable_budget.json) |
| B06 | [`short_target_touch_is_not_execution`](q15/fixtures/short_target_touch_is_not_execution.json) |
| R02 | [`short_zero_budget_with_untouched_protection`](q15/fixtures/short_zero_budget_with_untouched_protection.json) |
| R04 | [`short_stop_touch_precedes_unreachable_budget`](q15/fixtures/short_stop_touch_precedes_unreachable_budget.json), [`short_stop_cross_blocks_amendment`](q15/fixtures/short_stop_cross_blocks_amendment.json), [`short_target_touch_is_not_execution`](q15/fixtures/short_target_touch_is_not_execution.json), [`short_target_cross_blocks_amendment`](q15/fixtures/short_target_cross_blocks_amendment.json) |
| R05, R06 | [`short_adverse_move_keeps_both_active_levels`](q15/fixtures/short_adverse_move_keeps_both_active_levels.json) |
| R07 | [`short_promotion_boundary_6_favorable_ticks`](q15/fixtures/short_promotion_boundary_6_favorable_ticks.json) |
| R08 | [`short_closest_valid_stop_budget_boundary_5599_cents`](q15/fixtures/short_closest_valid_stop_budget_boundary_5599_cents.json) |
| R10 | [`one_contract_budget_boundary_below_closest_valid_stop`](q15/fixtures/one_contract_budget_boundary_below_closest_valid_stop.json) |
| R13 | [`six_tick_gap_makes_budget_unreachable`](q15/fixtures/six_tick_gap_makes_budget_unreachable.json) |
| R14 | [`valid_zero_entry_basis_with_stop_touch`](q15/fixtures/valid_zero_entry_basis_with_stop_touch.json) |
| C02, C04 | [`short_open_position_with_zero_exit_side`](q15/fixtures/short_open_position_with_zero_exit_side.json) |
| C03 | [`short_one_contract_with_zero_stop_leaves`](q15/fixtures/short_one_contract_with_zero_stop_leaves.json) |
| C05 | [`protective_legs_cannot_offset_quantity_errors`](q15/fixtures/protective_legs_cannot_offset_quantity_errors.json) |
| C07 | [`short_three_contracts_with_one_target_contract_missing`](q15/fixtures/short_three_contracts_with_one_target_contract_missing.json) |
| C08 | [`flat_with_exit_side_only`](q15/fixtures/flat_with_exit_side_only.json) |
| C09 | [`flat_with_only_stop_level_present`](q15/fixtures/flat_with_only_stop_level_present.json), [`flat_with_only_target_level_present`](q15/fixtures/flat_with_only_target_level_present.json) |
| C10 | [`snapshot_watermark_supersedes_same_sequence_protection_delta`](q15/fixtures/snapshot_watermark_supersedes_same_sequence_protection_delta.json) |
| P01, P03 | [`short_quantity_mismatch_precedes_crossed_stop`](q15/fixtures/short_quantity_mismatch_precedes_crossed_stop.json) |
| P02 | [`null_market_precedes_protection_mismatch`](q15/fixtures/null_market_precedes_protection_mismatch.json) |
