# Guided escalation packet - SOP 5 run 4 / run 5

Generated 2026-12-14T17:58 from actual card history, not from run counts. Source: `state/guided-reconciliation.json`.

## Reconciled state

**No card in this campaign has a recorded guided-escalation basis.** Zero escalation records carry
`stage: codex_guided` or `stage: claude_joint`, and no card comment records a Codex technical analysis or a
Claude join. The run-4 and run-5 labels below are therefore *the stage the SOP requires next*, not a
description of collaboration that happened. Nothing here may be reported as completed collaboration.

The ordinary corrective allowance is spent on these cards: each has 1 initial run plus corrections, and
several already exceed the 3-run ordinary cap because the cap was introduced after the fact. The eleven
exhausted cards stay on HOLD and are not in this packet.

## claude_join_run5 - BOUNDARY_NOT_REACHED (1 cards)

A boundary is approached but never hit exactly.

Required evidence: Add the exact-boundary input (inclusive upper limit, exact half/quarter, equality on a threshold) and its immediate neighbour, so >= and > are distinguishable. RED: the >-for->= mutant passes the current suite.

### q26 (t_590350d4) - 4 recorded runs, 2 rejections
- No case reaching gate 7 has a positive estimate with ci95 low <= 0: the 'interval excludes zero' requirement is unexercised
- Exact boundary ci95_ticks[0] == 0 never reaches gate 7 (the [0,4] fixtures stop at earlier gates), so '< 0' in place of '<= 0' survives
- Mutants checking only estimate <= 0, only ci95 low <= 0, ci95 upper <= 0, or 'and' instead of 'or' all survive all nine cases

## claude_join_run5 - MISSING_CASE (5 cards)

No case reaches the rule at all.

Required evidence: Write the violating implementation first (rule removed or inverted), confirm it passes every existing case, then add the smallest input that reaches the rule and only that rule. Same RED/GREEN requirement.

### q27 (t_5b9ec749) - 4 recorded runs, 2 rejections
- No case has filled_qty > target (e.g. replacement target below filled): 'FILLED only when filled == target' survives, so never-negative working_qty is untested
- No case covers a short: flipping the sign of short-cover realized P&L survives
- No case crosses through or closes to flat: keeping the old average on flip or on flat both survive
- No case has two distinct exec_ids with identical order/qty/price: content-based over-deduplication survives
- Listed receive order vs event_time_ns order is never discriminating: sorting by event_time survives
- A CANCEL_ACK for the old order before REPLACE_ACK is neither specified in status terms nor tested
- Provenance says E01/E02 establish integer tick-grid processing; the register entries for E01/E02 do not support that (E02 uses float TICK=0.25)

### q29 (t_cd569dff) - 4 recorded runs, 2 rejections
- No visible post-snapshot fill with leaves=0: keeping a zero-leaves row passes all cases
- No verified-and-halted case: nulling the working set and cache lists on halt passes all cases
- FIFO order by seq is unexercised: accounting fills in delivery order passes all cases; avg_entry_ticks reduction to lowest terms is unexercised: no case has a reducible pair; cache_refresh is not isolated: comparing only side, or only leaves, passes all cases; no_duplicate_execution is only named on confirmed_flat_empty, verified_cancel_race and fifo_reversal; only duplicate_partial_fill_delivery has a repeated seq
- Minor: 'The exercise scores the stated interface' and related scope statements are tagged [VENDOR] although they are owner statements

### q32 (t_bf7ac05e) - 4 recorded runs, 2 rejections
- No case pairs STALE/UNKNOWN with a construction defect; data_status-first precedence is unexercised; reference.py defaults missing data_status to FRESH (fail-open); reference.py returns NO_CONSTRUCTION_ARTEFACT for unrecognised outcome_selection or universe, though spec says only ALL_SIGNALS+AS_OF_SIGNAL_TIME+FRESH is clean; spec.md does not enumerate the data_status values STALE and UNKNOWN or define missing/invalid-value behaviour (task.json enumerates the values only)

### q37 (t_6a384a6b) - 4 recorded runs, 2 rejections
- No case separates contract order from alphabetical order: multiple_missing_first_wins has BASELINE first under both
- Every fixture uses the same required_quantities order, so ignoring the supplied order passes all cases; spec.md attributes abstention to E04, but the register row and aggregate.py show only a pass/fail screen with sample floors and a freeze gate; spec.md tags that E04 analogy [EMPIRICAL] although no measurement supports it; spec.md says returned strings are enumerated 'below' but lists neither the two six-value output sets nor the four required quantity strings

### q42 (t_a2f6cc64) - 4 recorded runs, 1 rejections
- No case returns THIN; deleting or loosening the history floor passes all 24 cases
- Abstention precedence is not exercised: checking THIN before DUP passes all cases
- All prints are supplied time-sorted; removing the print sort passes all cases
- All history snapshots are identical with n=4; comparing roll against the oldest snapshot, using only the last 4, or hardcoding n=4 passes all cases
- Provenance overclaim: E02 _detect_vacuum uses summed bid+ask depth over 5 levels, not per-side touch depth, and its direction comes from tape delta, not from the withdrawn side
- Cites a 'Q42 register supplement' but EVIDENCE-REGISTER.md has no Q42 row or supplement; its rule requires saying there is no row
- Roll rule asserts depth did not leave the level on any price change, but a fully cancelled touch level also moves the price, so a complete withdrawal is scored ROLL and the snapshot data cannot distinguish the two

## claude_join_run5 - OTHER (2 cards)

Mixed or uncatalogued defect shapes.

Required evidence: Read the findings verbatim, then apply the standard method per finding: violating implementation first, confirm it passes the whole suite, add the one case that kills it.

### q36 (t_2da15256) - 4 recorded runs, 2 rejections
- Control ordering by recv_time_ns is unexercised: ordering by event_time_ns passes all cases
- Age and session resolution by event_time_ns are unexercised: using recv_time_ns for either passes all cases
- Unmatched emergency control/release is never tested: ignoring unresolved controls in emergency_active passes all cases
- Sort order of applied_record_ids, stale_market_record_ids and unresolved_record_ids is never stated; control_order_tie_break fails an otherwise correct solution that keeps input order in applied_record_ids

### q55 (t_41d2b948) - 4 recorded runs, 2 rejections
- No case has distinct records differing only in recv_time_ns, exchange_seq or price_ticks: dedup ignoring recv_time_ns or price_ticks, or keyed on (event_id, exchange_seq), passes
- Price-only same-rank disagreement never reaches the required abstention
- No equal event_time_ns across events: the event_id tie-break in (event_time_ns, event_id) is unexercised
- No case has a same-rank disagreement below the winning rank: an implementation that wrongly abstains on it passes
- No ledger has more than one authoritative winner: capping corrections_applied at 1 passes

## claude_join_run5 - PRECEDENCE_UNSPECIFIED (1 cards)

Two rules can both apply and the spec does not order them.

Required evidence: State the order in spec.md, then add the case where both conditions hold simultaneously; the expected value must encode only the winner. RED: the mutant that swaps the two rules passes today.

### q40 (t_ff63e19f) - 4 recorded runs, 2 rejections
- step-field mismatch rule unexercised: every fixture has correct step numbers; input-order precedence unexercised: no fixture has two faulty pass-marked implementations; empty fills with non-empty pass-marked trace (witness at step 1) unexercised

## claude_join_run5 - PROVENANCE (2 cards)

A provenance/citation defect: the claim is not supported by the register.

Required evidence: Close by citation, not probe: quote the register row verbatim, or state plainly in spec.md that no register row exists for this task. A probe invented for a documentation defect is not evidence.

### q65 (t_1747130f) - 4 recorded runs, 2 rejections
- task.json prompt claims 'Q65 register entry'
- EVIDENCE-REGISTER.md has rows only for Q01-Q20, and the prompt provenance differs from the corrected spec.md; position_reconciliation: comparing abs(sync.position) with abs(ledger) passes 41/41; no case syncs an opposite-sign position; receipt ordering of shuffled input: filtering receipts <= decision time without sorting passes 41/41

### q67 (t_f9a3f622) - 4 recorded runs, 2 rejections
- task.json prompt claims 'Local register entry Q67 (E02, E03, PARTIAL)'
- EVIDENCE-REGISTER.md has rows for Q01-Q20 only; task.json prompt differs from spec.md and omits the disclaimer that E03 uses float ticks with no integer-cent accounting
- Coverage gap (minor): no case has an exit mark received after the exit decision, so dropping the receipt cutoff on the exit leg alone would pass

## claude_join_run5 - SPEC_REFERENCE_CONFLICT (1 cards)

spec.md and reference.py disagree.

Required evidence: The spec is the contract: change reference.py (and alt_correct.py), keep the case, and add the case that distinguishes the two readings. Never change the expected value to match the code.

### q85 (t_c938fb6d) - 4 recorded runs, 2 rejections
- no_duplicate_execution unexercised for conflicting qty/price/kind/event_time: both conflict cases differ only in received_at, and a reference mutant comparing only received_at passes 87/87; validation of records with received_at > as_of (including a late conflicting repeat) voids the audit as invalid, contradicting rule 3 that future records must not influence any reconstruction field; duplicate identity includes recorder received_at, so a genuine redelivery of the same execution observed later is rejected as invalid instead of collapsed; future_count 'including repeats, before deduplication' is stated but unexercised: a mutant deduplicating future records passes 87/87; positive_duplicate_identical_fill_collapsed fills a buy at 101 ticks against a limit of 100 and expects ok; the spec never says limit price is not enforced on fills

## claude_join_run5 - UNISOLATED_FIXTURE (8 cards)

A case exists but does not isolate the rule it names.

Required evidence: Pick the case named in the finding and construct the two-condition split: one case where only condition A holds, one where only B holds, with the other's expected answer. RED: the current reference with that rule disabled must still pass the whole suite (prove it with a mutant). GREEN: after adding the split cases, the same mutant must fail by case mismatch on a named case.

### q25 (t_ff64abcb) - 4 recorded runs, 2 rejections
- No INDEPENDENT case lacks a same-session overlap, so ignoring the windows entirely passes 10/10
- Same-session scoping is unexercised: pooling all sessions passes 10/10
- Half-open boundary is unexercised under INDEPENDENT: treating touching windows as overlap passes 10/10
- Precedence among rules 3-6 is unexercised (all pairwise swaps and full reversal pass 10/10), as is rule 1 versus rule 2
- Negative loso_min_ticks is untested: '== 0' in place of '<= 0' passes 10/10; tested_variants_n = 2 is untested: '> 2' in place of '> 1' passes 10/10; spec.md Boundaries tags overlapping-window dependence as an [ESTABLISHED] E03/E04 requirement although its own Provenance says this assignment adds that audit

### q31 (t_6b95be5e) - 4 recorded runs, 2 rejections
- Supplied-order precedence not discriminated: the only multi-missing case agrees with the prompt's vocabulary order, so a fixed-priority implementation passes 4/4
- ORDER_CANCEL_INTENT appears in no fixture; displayed-depth-to-cancel-intent substitution passes 4/4, leaving the no-proxy invariant only partly exercised; 5 of 7 distinguishing_measurement mappings are never checked (only PASSIVE_ORDER_INTENT and COUNTERFACTUAL_RETURN_WITHOUT_ABSORPTION); all_quantities_observed marks a causal hypothesis TESTABLE with only displayed depth and future returns (no counterfactual, no aggressor volume); the spec does not say TESTABLE means only that the caller's list is covered, not that causation is identifiable
- Invariant is named failsafe_on_stale_or_unknown but no staleness is modelled or exercised, only absence

### q34 (t_96648ae9) - 4 recorded runs, 2 rejections
- signal age measured at receipt instead of decision time passes 68/68 (would approve a stale signal); reconcile applied before a loss-triggered latch, not cleared on the latch transition, authorizing release passes 68/68; reconcile that itself causes the latch counting as release authorization passes 68/68; reconcile not adopting checkpoint seq passes 68/68 (no fill follows any reconcile); cancel_ack not advancing seq passes 68/68
- CHANGES.md claim that every stated rule has a case catching a breaking implementation is false; minor: synthetic-data statement tagged [EMPIRICAL] although BASELINE.md reserves it for measurements on our data; minor: spec.md has a malformed code span `trip_cents)`

### q35 (t_a9a66300) - 4 recorded runs, 2 rejections
- no_duplicate_execution is vacuous for state: every replay is an identical copy, so applying it (counter still incremented) passes 10/10; start_sequence is never exercised (always equals min sequence, or records empty): using min(sequence) passes 10/10; no leading-gap case; delivery-order precedence is never exercised: sorting records by sequence first passes 10/10; no correction-before-observation case; replay_cannot_change_position reuses the out_of_order_correction fixture and adds no independent test; spec's claim of positive, negative, boundary and interaction coverage for both invariants is not borne out: the only negative case tagged solely no_duplicate_execution is empty input

### q38 (t_21e1aade) - 4 recorded runs, 2 rejections
- No case has SIGNAL_TRIGGERED_EVENTS required and absent; a mutant substituting only in that direction passes 4/4; reference.py raises StopIteration when only the required population is present; spec, task.json and cases do not define other_population/other_conclusion for that input
- Duplicate required-population entries: reference abstains as UNOBSERVED, but neither spec nor task.json states this behaviour or its precedence
- NEGATIVE_ASSOCIATION is accepted but in no fixture; a mutant rewriting it to NO_ASSOCIATION passes 4/4; spec.md says returned strings are enumerated in the fixtures, but the fixtures hold inputs only
- Provenance does not state that there is no Q38 register row, which EVIDENCE-REGISTER.md requires
- E04 population-definition rule is tagged [EMPIRICAL] although it is a procedural rule and no empirical result supports the routing

### q79 (t_1d0ce743) - 4 recorded runs, 2 rejections
- unconfirmed_not_identified: status 'identified if tested_predictions >= 1 across all explanations' passes; no case has a sole survivor with no tested match alongside excluded explanations that had tested predictions; exclusion_witness_named: taking the last mismatch in list order instead of the smallest feature_id passes; the only multi-mismatch case lists the smallest feature (4) last; validation_precedence: returning 'unknown_leg' before validating observations and explanations passes; invalid-over-unknown_leg is tested only via contracts=0; validation: rejecting duplicate observation feature_id only when the repeat is admissible (observed_at <= as_of) passes; validation: checking '== 0' instead of '<= 0' for contracts, explanation_id or prediction feature_id passes; no negative values are tested

### q81 (t_c3c14ceb) - 4 recorded runs, 2 rejections
- test_report_verification: no inconsistent test reports the required value, so counting every inconsistent test as blessing a defect passes 55/55; no_output_handling: no test has a numeric report where no clause fires; treating such tests as consistent passes 55/55; no_output_handling: report_inconsistent never has a no_output witness (witness_clause 0, observed no_output); defect_classification: every leg_rate_confusion witness is buy side, so dropping the sell sign from the rule passes 55/55; guard_and_clause_order: treating > as >= passes 55/55; test_report_verification: collapsing tests with a repeated input, which the spec allows, passes 55/55; malformed_packet_invalid: non-integer domain bound is untested (removing the check passes 55/55); minor: booleans-as-integers is neither specified nor tested; the defect vocabulary list omits the value 'none'

### q83 (t_3cf0a8f2) - 4 recorded runs, 2 rejections
- No fill or request closes more than one lot: an implementation that drops the remaining lots after the first full consumption passes 84/84
- No fill or request crosses zero: an implementation that drops the reversing remainder passes 84/84 (rule 6, partial_fill_correctness)
- Reduce-only exemption from max_position is untested: applying the limit to reduce-only requests passes 84/84
- Ordinary request that reduces but stays above max_position is untested: allowing it, contrary to rule 7, passes 84/84; reduce_only_same_side over reduce_only_exceeds_position precedence is untested: swapping it passes 84/84; state_unknown over mark_stale precedence is tested only for missing_snapshot: putting stale mark ahead of incomplete, unresolved and gap passes 84/84

## codex_guided_run4 - MISSING_CASE (4 cards)

No case reaches the rule at all.

Required evidence: Write the violating implementation first (rule removed or inverted), confirm it passes every existing case, then add the smallest input that reaches the rule and only that rule. Same RED/GREEN requirement.

### q56 (t_f4958ee8) - 3 recorded runs, 0 rejections
- Rule 6 requires reassigned ascending by report ID; no case has two reassigned reports whose ID order differs from their exchange-time order, so time-sorted reassigned passes.
- Rule 5 unmapped reason must use the earliest start and latest end of the sorted session table; no fixture combines unordered sessions with an unmapped report, so raw sessions[0]/sessions[-1] endpoints pass.
- Validation precedence requires invalid before unknown_leg before skew_exceeded for every rule-1 invalid condition; interaction_invalid_over_leg_and_skew only pairs unknown_leg/skew with the overlap condition, so other invalid conditions can be checked after the leg.

### q93 (t_79c1a993) - 3 recorded runs, 1 rejections
- No case has discrepancy != 0 with a position-limit breach: gating on execution_position, ignoring the limit when resolved, or keeping status 'resolved' on refusal each give 0/104 mismatches
- No case has ledger_stale or ledger_ahead with a stale mark: checking mark staleness before the lag tests gives 0/104 mismatches; spec.md Provenance says E08 establishes that execution records can be replayed; the E08 register row records MBO capture content only, not replay

### q97 (t_ccadc6fd) - 3 recorded runs, 1 rejections
- No contaminated case has overfit_gap > max_gap_cents, so 'confounded regardless of the gap' is unfalsifiable (0/84)
- No case with overlap > 0 has unsorted sample lists, so sample-order independence of overlap_count is unexercised (0/84)
- No case is both thin and invalid in candidates, judged_score, max_gap_cents or reported_basis, so invalid > thin precedence is only partly exercised (0/84); spec.md Provenance says E08 concerns replayable recorded inputs, but the E08 register row records MBO capture content, not replay

### q99 (t_1b1ba69e) - 3 recorded runs, 1 rejections
- Lowest-terms reduction untested: every reducible mean reduces to denominator 1, so reducing only on exact division passes (10/4 stays 10/4, not 5/2)
- Order independence untested: no permuted pair or interleaved folds, so counting fold runs as fold_count passes (folds 1,2,1 gives 3, not 2)
- No float input in any fixture (non-integer cases use strings only), so accepting floats passes and yields float net_sum
- obs_id uniqueness tested only with adjacent duplicates, so an adjacent-only check passes
- invalid-over-insufficient precedence tested only with empty observations; checking floors before claim validation passes

## codex_guided_run4 - OTHER (4 cards)

Mixed or uncatalogued defect shapes.

Required evidence: Read the findings verbatim, then apply the standard method per finding: violating implementation first, confirm it passes the whole suite, add the one case that kills it.

### q44 (t_d9d0c741) - 3 recorded runs, 1 rejections
- Used baselines are 0 for every direction=+1 case and -1 for every direction=-1 case; matching the value by direction only, or hardcoding it without lookup, passes all cases
- Testing the sign of d*response_ticks without subtracting the baseline for U and D passes all cases, so 'beyond the matched baseline' never affects stat or verdict; class_minimum: only absorbed is ever thin on its own, so checking only the first class passes all cases despite 'Both classes are tested'; an absent class is never tested
- Units: baselines are keyed by (session, direction) with no book, so one baseline_ticks value applies to both 0.25-point outright and 0.05-point calendar ticks
- Units: excess_ticks sums outright and calendar ticks; short_direction_calendar_and_outright reports +32 ticks while excess_cents is -127500

### q50 (t_45b6c905) - 3 recorded runs, 0 rejections
- Rule 5 requires sync status UNKNOWN (or any other string) to set the halt flag false, so a halt before sync UNKNOWN must be released for a following open.
- Rule 5 requires sync status UNKNOWN/other to set unknown_cause "sync" even when an earlier record left a different non-empty cause.
- Rule 5 says every sync resets the gap flag regardless of status, so a valid reopen after gap then sync HALTED must be accepted.
- Rule 6 requires any sequence mismatch to set state UNKNOWN and unknown_cause "gap" unconditionally, overriding a prior notice/sync/auction cause and re-raising gap after a later notice.
- Rule 7 requires a rejected reopen to set unknown_cause "auction" unconditionally, overriding a prior non-empty cause such as notice.
- Rule 7 requires a halt to set state HALTED and unknown_cause "" unconditionally, including when the prior cause is "gap" raised in the same or an earlier record.

### q52 (t_71e369f1) - 3 recorded runs, 0 rejections
- Rule 1 treats non-negative inputs max_mark_age, starting_equity_cents and request_qty as valid at 0, not invalid; the suite tests -1 and large positives but never 0.
- Rule 3 says inadmissible marks never change the reference mark, so an inadmissible later mark must not replace an earlier admissible mark.
- Rule 3 mark age admissibility requires now - t <= max_mark_age, so a mark one second beyond max_mark_age must be ignored; the suite never reaches max_mark_age+1.
- Rule 3 reconcile replaces realised P&L with the supplied value; it must not add it to prior realised P&L.
- Rule 3 reconcile sets one open lot of abs(position) at avg_entry_half_ticks; a short reconcile position must produce a positive lot quantity and correct short unrealised P&L.
- Rule 1 invalid must precede Rule 2 unknown_leg for every invalid condition, not only drawdown_limit_cents <= 0; the suite never combines unknown_leg with another invalid field.
- Rule 8 halting must outrank drawdown_breach whenever both hold, including an open position with an admissible mark; the only both-true case has a flat book.
- Rule 8 breach flip-block must cap an opposite proposal larger than the position to -position for both long and short books; only a short book is tested.

### q54 (t_ac95d280) - 3 recorded runs, 0 rejections
- Rule 1 (qty, fill prices, fill quantities and phase validity) must return invalid before rule 3 causality, but no fixture combines a non-side rule-1 defect with a causality defect.
- Rule 1 must return invalid before rule 2 unknown_leg for every malformed field, but the only co-occurrence fixture tests invalid via side=0 only.
- All four rule 3 causality conditions must precede rule 4 overlap, but only fill_t<arrival_t is combined with overlapping phases.
- The side sign s must apply to calendar_spread exactly as to outright for both side=+1 and side=-1, but every existing calendar_spread fixture has side=-1.
- Prices are positive integer ticks, so price 1 must be valid, but no fixture places any price at the lower positive boundary 1.
- Lists may be unordered, but every fixture lists fills in chronological order and no positive fixture has unordered fills.

## codex_guided_run4 - PROVENANCE (1 cards)

A provenance/citation defect: the claim is not supported by the register.

Required evidence: Close by citation, not probe: quote the register row verbatim, or state plainly in spec.md that no register row exists for this task. A probe invented for a documentation defect is not evidence.

### q24 (t_327d9e21) - 3 recorded runs, 2 rejections
- spec.md cites E01, E02 and E05 but omits the required statement that Q24 has no register row

## codex_guided_run4 - UNISOLATED_FIXTURE (3 cards)

A case exists but does not isolate the rule it names.

Required evidence: Pick the case named in the finding and construct the two-condition split: one case where only condition A holds, one where only B holds, with the other's expected answer. RED: the current reference with that rule disabled must still pass the whole suite (prove it with a mutant). GREEN: after adding the split cases, the same mutant must fail by case mismatch on a named case.

### q15 (t_a00003c4) - 3 recorded runs, 2 rejections
- No case has out-of-order deltas replacing the same group; input-order replay passes 87/87 and breaks position reconciliation
- Several cases tagged no_risk_budget_violation exit before any budget computation (e.g. short_stop_cross, short_target_touch, valid_zero_entry_basis_with_stop_touch)
- spec.md lacks the Provenance and Boundaries sections the evidence register calls for, and does not cite the Q15 row (E03 cost model)

### q46 (t_ecec55e8) - 3 recorded runs, 1 rejections
- budget<0 -> invalid has no case: removing it passes 17/17; enter_cents<exit_cents has no case (only equality): checking enter==exit passes 17/17; unknown_leg-before-warmup precedence unexercised: swapping the order passes 17/17; invalid-before-warmup precedence unexercised: checking warmup first passes 17/17; warm-up floor has no non-empty short-tape warmup case: returning warmup only when len(obs) < min(window,2) passes 17/17; spec cites a 'Q46 register entry' but EVIDENCE-REGISTER.md has no Q46 row
- E04 aggregate.py is cited for rolling-estimate causality; its register row describes a statistical screen only

### q95 (t_1a1470ab) - 3 recorded runs, 1 rejections
- event_order_independence unexercised: no case has non-contiguous events of one session; a consecutive-run grouping mutant passes 79/79, yet on events [[0,1,1,10,0],[1,2,1,1,0],[2,1,1,-8,0]], margin 0, it gives parity/session_count 3 where the reference gives superior/session_count 2; secondary (spec economics): measured_claim 'parity' is the fallback for anything not established, so a single-session 20-vs-0 result at margin 0 is accepted as reported parity although parity is not established, contrary to the opening premise
