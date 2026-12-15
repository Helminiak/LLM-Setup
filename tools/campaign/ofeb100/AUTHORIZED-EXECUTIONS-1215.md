# OFEB-100 D1/D2/D3 authorized executions — results (2026-12-15)

Owner scope: https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-7667150812, amended 2026-12-15T08:31:15Z with the narrow D1/D2/D3 exceptions and execution controls; updated body read back (26010 chars; sha256 `91ffca6c9ed611ab91dfae45f6dc2a9089fdab099ce73591f4144d33d9f7e29d`). Pre-execution source HEAD `16f69c0c5dbfd13fc498d0bc3bba09889d08a03e`; plan and RED/GREEN criteria: `EXECUTION-PLAN-1215.md`/`.json`.

## Execution summary

Eleven tasks executed once each under the single-use exceptions; Q78 parked before execution because its mandatory Claude-collaboration prerequisite is not met. Deterministic CPU validators and receipts passed for all eleven after execution; mandatory first-line independent review was run by DeepSeek Flash (subscription) for each completed execution. All eleven first-line reviews returned further corrections: **no new assignment was accepted**, and no independent-acceptance packet became admissible. No extra run was taken; no counter was reset; no held/frozen task was modified; no production inference setting changed.

Worker lane: qualified local GPU worker GSQ (`gsq-worker-gpu1`) handled the completed corrections. Basalt GPU0 was tried first for Q15 (succeeded) and Q46/Q39 (hung twice with zero GPU utilization, zero task artifact output); those two dispatch failures were voided under the existing rule and retried once on GSQ. The shared Basalt model/guard was not restarted (forbidden) and was removed from corrective dispatch after the second equivalent failure. DeepSeek subscription was used only for mandatory first-line reviews.

| Group | Task | Card | Non-void runs | Voided dispatch failures | Receipt | First-line | Remaining findings | Accepted? |
|---|---|---|---:|---|---|---|---:|---|
| D1 | q15 | `t_a00003c4` | 6 | 0 | PASS | RETURN_WITH_CORRECTION | 2 | no |
| D1 | q44 | `t_d9d0c741` | 6 | 1 | PASS | RETURN_WITH_CORRECTION | 5 | no |
| D1 | q46 | `t_ecec55e8` | 6 | 1 | PASS | RETURN_WITH_CORRECTION | 3 | no |
| D1 | q78 | `t_dfd61882` | 5 | 0 | PASS | RETURN_WITH_CORRECTION | 6 | parked (prerequisite) |
| D2 | q27 | `t_5b9ec749` | 6 | 0 | PASS | RETURN_WITH_CORRECTION | 4 | no |
| D3 | q28 | `t_0faabf1b` | 4 | 0 | PASS | RETURN_WITH_CORRECTION | 9 | no |
| D3 | q30 | `t_e3d53d18` | 4 | 0 | PASS | RETURN_WITH_CORRECTION | 6 | no |
| D3 | q39 | `t_34efddba` | 4 | 1 | PASS | RETURN_WITH_CORRECTION | 5 | no |
| D3 | q48 | `t_f521e2ca` | 4 | 0 | PASS | RETURN_WITH_CORRECTION | 3 | no |
| D3 | q49 | `t_f2999838` | 4 | 0 | PASS | RETURN_WITH_CORRECTION | 6 | no |
| D3 | q87 | `t_58a040ed` | 4 | 0 | PASS | RETURN_WITH_CORRECTION | 2 | no |
| D3 | q91 | `t_96d1f475` | 4 | 0 | PASS | RETURN_WITH_CORRECTION | 4 | no |

## Actual defects resolved per executed task (from bound first-line review summaries)

### q15 (D1, `t_a00003c4`) — receipt PASS; first-line returned 2 finding(s)
- Resolved/current state: Prior three audit findings are addressed on disk: spec has Provenance and Boundaries citing Q15/E03, task.json prompt matches spec, out-of-order delta/snapshot cases and corrected budget tags are present, and inventory validator passes with m1-m24 caught. Two spec-enforced behaviours remain unfalsifiable: a stop-only amendment with unchanged target is never expected in any of the 99 cases, and sequence_gap is never jointly true with missing_state or stale_state, leaving their precedence untested. Mutants violating each rule pass all 99/99 cases. RETURN_WITH_CORRECTION with two new fixtures/cases and probe mutants.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. Spec requires amend_pair whenever at least one level changes, including a stop-only change when the target stays unchanged; no case has new_target == target and new_stop != stop, so a candidate that holds whenever the target is unchanged passes every case.
  2. Spec precedence table requires sequence_gap before missing_state and stale_state; every current gap fixture has complete fresh groups, so no case makes sequence_gap co-occur with missing_state or stale_state and a candidate checking missing/stale before gap passes every case.

### q44 (D1, `t_d9d0c741`) — receipt PASS; first-line returned 5 finding(s)
- Resolved/current state: Validator passes (29 cases, 58 assertions, all mutants caught), so the six prior audit findings are closed. Five behavioural gaps remain, each demonstrated by a mutant the current suite accepts: the -29 SCS boundary is unexercised (rev at <= -29 passes), the class 'sessions' output field is always 6, calendar tick_cents and book-keyed baseline matching are only exercised at direction=-1, and per-burst direction is uniform in every accepted case. Each needs one new fixture (plus mutated expectation review) and a registered mutant.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. Class verdict must be 'rev' only when SCS <= -30; an SCS of -29 must be 'indistinct', so the negative threshold must be bracketed from both sides.
  2. Each class row's 'sessions' field must be the number of distinct sessions in that class, even when that differs from the packet-wide session count or from 6.
  3. tick_cents is 1250 for 'outright' and 250 for 'calendar' regardless of direction; a direction=+1 calendar burst must be weighted at 250 cents.
  4. A baseline row matches only bursts with the same session, direction AND book; the book key must be enforced for direction=+1 as well as direction=-1.
  5. For each burst of a class, d is that burst's own direction; a class may mix direction=+1 and -1 bursts in the graded path.

### q46 (D1, `t_ecec55e8`) — receipt PASS; first-line returned 3 finding(s)
- Resolved/current state: Prior audit findings are closed: m9-m15 and new fixtures now catch budget<0, inverted band, both precedences, short-tape warmup, window==1 and zero budget, and the provenance section now correctly denies a Q46 register row and rolls back the E04 citation. Three falsification gaps remain: only window==0 exercises window<1 (a window==0 guard passes), only budget==-1 exercises budget<0 (a budget==-1 guard passes), and no case uses nonpositive thresholds, so a mutant rejecting enter_cents<=0 passes despite Rule 1's exhaustive invalid list.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. Rule 1 requires status invalid for any window < 1, but the suite only exercises window == 0, so a guard written as window == 0 is not falsified.
  2. Rule 1 requires status invalid for any budget < 0, but the suite only exercises budget == -1, so a guard written as budget == -1 is not falsified.
  3. Rule 1's invalid list is exhaustive (only window<1, enter_cents<=exit_cents, budget<0), so nonpositive thresholds such as enter_cents=0, exit_cents=-1250 must be accepted, but no case uses nonpositive thresholds.

### q27 (D2, `t_5b9ec749`) — receipt PASS; first-line returned 4 finding(s)
- Resolved/current state: The seven prior audit findings are closed by the updated fixtures (m9-m20 all caught; validator passes 40/40 assertions). Four falsifiable behaviours still survive: duplicate exec_id keyed on (exec_id, order_id) or (exec_id, side) passes because only qty/price vary; fills after CANCEL_ACK are untested so dropping them passes; FILL.side is ignored without effect because every fixture matches chain.side; ignoring SUBMIT in the known-order prescan passes because every SUBMIT is the root. Add four fixtures; reference and augmented suite verify each rejects the probe.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. Duplicate exec_id must be ignored regardless of any other field, but a candidate keying dedupe on (exec_id, order_id) or (exec_id, side) passes every case.
  2. A FILL is authoritative even after an acknowledgement, but a candidate dropping all fills after any CANCEL_ACK passes because no fixture places a fill after a CANCEL_ACK.
  3. FILL has its own side and BUY adds / SELL removes contracts, but a candidate using chain.side for every fill passes because all fixtures have fill.side == chain.side.
  4. SUBMIT order_id must contribute to the known chain IDs (reference.py seeds known from SUBMIT), but ignoring SUBMIT passes because every SUBMIT uses root_order_id.

### q28 (D3, `t_0faabf1b`) — receipt PASS; first-line returned 9 finding(s)
- Resolved/current state: Validator passes 19/19 cases and all 17 mutants, but eight targeted violating implementations pass the whole suite uncaught. Exec-ID dedup keyed on payload, acknowledgement suppressing a later execution, stale venue-snapshot dropping, UNKNOWN resurrection, execution mutating CANCELLED, dedup skipped for stale executions, post-RELEASE re-inhibit, and overfill all survive. The written spec is therefore not fully enforced; new fixtures and probes are required. The CANCELLED/FILLED working_qty contract is also underspecified relative to the reference.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. A duplicate execution with the same exec_id must be ignored regardless of differing side, qty, order_id or price; every duplicate fixture repeats an identical payload, so dedup keyed on the full record passes.
  2. An acknowledgement never changes accounting and must not mark its exec_id consumed, so an acknowledgement arriving before its matching execution cannot suppress that execution.
  3. Only market records age out; a venue_snapshot older than market_max_age_ns must still be applied, but every snapshot fixture has age <= market_max_age_ns.
  4. A later venue snapshot is authoritative and can set an order from UNKNOWN back to WORKING; no fixture re-snapshots an UNKNOWN order as WORKING.
  5. Only a WORKING order can be reduced or transition to FILLED by an execution; a CANCELLED (or FILLED) order must keep its state, but no fixture delivers an execution to a non-WORKING order.
  6. Duplicate-exec_id suppression must hold for stale executions too, since stale executions are still applied; no fixture repeats an exec_id where the execution is older than market_max_age_ns.
  7. INHIBIT persists until a later RELEASE, so a second INHIBIT after a RELEASE must re-inhibit; fixtures exercise only INHIBIT->RELEASE, never RELEASE->INHIBIT.
  8. An execution that exceeds a WORKING order's remaining quantity must clamp working_qty at zero and transition to FILLED; no fixture has qty > working_qty, so unclamped negative working_qty passes.
  9. The spec says a venue snapshot sets state and working quantity and only says UNKNOWN must have zero working_qty, but reference.py forces working_qty 0 for CANCELLED and FILLED snapshots even when the fixture supplies nonzero working_qty.

### q30 (D3, `t_e3d53d18`) — receipt PASS; first-line returned 6 finding(s)
- Resolved/current state: The two text audit findings are now present in spec.md (line 50 no-register-row disclosure, line 57 [OWNER] synthetic-fixture boundary), but task.json prompt omits Provenance and Boundaries entirely. Five behavioural rules remain unfalsifiable: market selection by event time before receipt time, permit_qty zero boundary, recv filtering for halt records, cancel_ack for an ID outside the working set, and a single fill matching across multiple FIFO lots. Each violating implementation passes all 30 current cases at 0/30 mismatches.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. Market observation selection must rank greatest usable event_time_ns before greatest recv_time_ns before later list item; no case has two usable markets with different event times where the older event has the later receipt.
  2. route_entry_qty is the full request only when status is ready and request_qty <= permit_qty; permit_qty is nonnegative, so the zero boundary must route zero.
  3. Every record kind, including halt, is included only when recv_time_ns <= decision_time_ns.
  4. cancel_ack removes the indicated entry ID only if it is in the working set; an acknowledgement for a non-member must be a no-op.
  5. Accounting must match each fill against opposite inventory in FIFO order across all opposite lots, consuming multiple lots when the fill quantity exceeds the first lot.
  6. The candidate-facing prompt must carry the complete contract, including the Provenance no-register-row disclosure and the Boundaries synthetic-fixture [OWNER] statement that closed the two audit findings.

### q39 (D3, `t_34efddba`) — receipt PASS; first-line returned 5 finding(s)
- Resolved/current state: The five listed audit items are addressed in the current spec and CITATIONS, and validate_assignment.py passes. However, five spec-violating implementations still pass all 24 grader assertions: an interval widened downward by one tick; the no-divergence sentinel expected_action copied from default_action; negative unmatched inputs defaulting to NONE; observed_runs sorted by input_ticks before selecting the first mismatch; and an empty observed_runs record with self_tests_passed=0 declaring a fault. Minimum fixture and expected-value corrections are specified below.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. Spec requires each rule to match the closed integer set [min_input_ticks, max_input_ticks], but no fixture observes an input at min_input_ticks - 1, so widening every interval downward by one tick is not falsified.
  2. Spec requires the no-divergence sentinel to return expected_action=NONE and observed_action=NONE, but every no-divergence fixture has default_action=NONE, so using payload default_action as the sentinel expected_action is indistinguishable.
  3. Spec requires default_action to fill the rest of the integer input domain, but no fixture has an observed run below every rule, so skipping default_action on negative unmatched inputs is untested.
  4. Spec requires observed_runs list order to give the first mismatch precedence over later mismatches, but every fixture lists observed_runs in ascending input_ticks order and first_witness_wins' first mismatch is also its minimum tick, so sorting by input_ticks is undetectable.
  5. Spec requires an empty observed_runs list to take the no-divergence path regardless of self_tests_passed, but the only empty-record fixture sets self_tests_passed=1, so faulting on empty plus marker zero is untested.

### q48 (D3, `t_f521e2ca`) — receipt PASS; first-line returned 3 finding(s)
- Resolved/current state: Validator passes all mutants, and the prior audit's listed defects are fixed, but three falsifiable gaps remain: rule 5 normal-vs-cost precedence is untested; rule 1 precedence over rules 2/3 is only exercised for side+unknown and baseline+stale, not per invalid field; and rule 1's non-integer qty clause is unfalsifiable and omitted by alt_correct. I wrote passing implementations breaking each property and they pass all 58 assertions.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. Rule 5 must return status normal whenever excess_ticks == 0 even if net_cents <= 0, but no case has excess_ticks 0 with non-positive net_cents, so checking net_cents <= 0 before excess_ticks == 0 passes the suite.
  2. Rule 1 invalid status must precede rule 2 unknown and rule 3 stale for every invalid field (instrument, side, qty, max_age, baseline), but only side+unknown and baseline+stale combinations exist, so moving the qty, instrument, max_age or baseline check after rule 2/3 passes the suite.
  3. Rule 1 requires status invalid when qty is not an integer, but no fixture supplies a non-integer qty and alt_correct omits the type check, so an implementation with only qty <= 0 passes all 58 assertions.

### q49 (D3, `t_f2999838`) — receipt PASS; first-line returned 6 finding(s)
- Resolved/current state: The outstanding no-register-row audit finding no longer reproduces: spec.md line 5 contains the disclosure and task.json prompt matches spec.md byte-for-byte. However six behavioural mutants that violate the written contract pass all 29 cases (58 assertions): closed-before-incomplete precedence, rule-3 abstentions before no_match, duplicate sell-price aggregation, receive-time priority, empty-snapshot missing, and empty-book no_match. Add targeted cases and fixtures; validator currently PASSes and stays PASS after correction.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. Rule 1 auction_closed must precede rule 3 incomplete when decision_time_ns >= auction_time_ns and a visible selected snapshot is incomplete.
  2. Rule 3 stale and incomplete abstentions must precede rule 5 no_match, including when the selected book has zero executable lots.
  3. Rule 4 requires adding all buy and sell rows, including multiple rows at the same price, on both sides of the book.
  4. Rule 2 says recv_time_ns sets availability while event_time_ns and revision set version priority; a later receive of an older event must not outrank an earlier-received newer event.
  5. Rule 2 must return missing for an empty snapshots list when decision_time_ns < auction_time_ns, not only when snapshots exist but are filtered out.
  6. Rule 5 must return no_match for a complete book whose ladder has zero executable lots even when all books, lists and market lots are empty, rather than missing or incomplete.

### q87 (D3, `t_58a040ed`) — receipt PASS; first-line returned 2 finding(s)
- Resolved/current state: The cited baseline-permutation gap is closed (case 50 permutes all six matched baseline rows; m18 is caught, 126/126 assertions with reference). However two spec rules remain unfalsifiable: the event_id >= 0 lower bound and the min_sessions >= 1 lower bound. Reference mutants that drop event_id<0 or relax min_sessions to <0 pass all 63 cases (126 assertions), so invalid-input enforcement is incomplete.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. Rule 1 requires status "invalid" when event_id is an integer but negative (event_id >= 0), yet no case supplies a negative integer event_id.
  2. Rule 1 requires status "invalid" when min_sessions is not an integer >= 1, but the lower boundary 0 and negative values are never exercised for min_sessions.

### q91 (D3, `t_96d1f475`) — receipt PASS; first-line returned 4 finding(s)
- Resolved/current state: The prior audit findings are closed (m24-m38 caught, 75 cases), but four spec-required behaviours remain falsifiable: rule 1 invalidity never co-occurs with rule 5 ambiguity so invalid-before-ambiguous precedence is untested; seven-element records are never rejected; bool price_tick is rejected only on outright, never on a calendar spread; and no packet has multiple corrections with differing materiality, so per-correction thresholding is untested. I built implementations violating each and all four pass 150/150 assertions.
- Remaining blockers (first-line criteria, current revision artifact match=True):
  1. Rule 1 invalid-input rejection must take precedence over rule 5 ambiguity when a packet is both invalid (e.g. unknown leg) and contains an ambiguous id.
  2. Rule 1 requires a record to be a six-element list; a seven-element record must be rejected as invalid.
  3. Rule 1 states true/false are not integers for every integer field; price_tick=true on a calendar_spread leg must be invalid, not merely on an outright leg.
  4. Rule 7 applies the materiality threshold per correction; with multiple corrections whose individual deltas are below materiality_cents but whose sum is above it, material_correction_count must be 0, and with mixed materiality it must count only the material correction.

### q78 (D1, `t_dfd61882`) — parked before execution

- Mandatory prerequisite unsatisfied: existing escalation is Codex-guided only and `CLAUDE-JOIN.md` contains no q78 Claude-collaboration evidence (case-insensitive absence). Per D1, no authorization was created and the card was parked with its original state preserved; no run occurred.

## Reusable DR100 assets updated

- All eleven changed task trees validate: `validate_assignment.py` prints `VALIDATED PASS` for q15, q44, q46, q27, q28, q30, q39, q48, q49, q87, q91; frozen accepted 26 task trees are untouched.
- D1 reference implementations preserved byte-identical: q15 `1c97bd25fe1edafc…`, q44 `dc4ba080f31420cd…`, q46 `545f78192708a5e1…`, q78 `96d073ac21d6eb1d…`; cases expanded q15 93→99, q44 20→29, q46 22→24.
- Q27 reference/grader correction changed reference sha to `0534ac25c30104fb…` and cases 15→20; prior seven audit findings closed by first-line review, four new coverage gaps remain (reusable reference with coverage-open label, not accepted).
- D3 suites expanded and validated: q28 19 cases, q30 30, q39 12, q48 29, q49 29, q87 63, q91 75; `DR100-REUSABLE-ASSETS-1215.json` now carries the current reference hashes/case counts and the authorized execution outcomes.
- Deterministic metadata repairs were made only to make worker-produced evidence visible to the existing checks (recorded here, no code logic added): q15 PROBES mutant `.py` suffix normalized; q30 non-numeric mutant filenames `m_*.py` renamed to validator-discoverable `m4..m15` with PROBES updated; q49 added the exact audit-defect citation closure quote already present in spec.md. These are recorded evidence hygiene, not new implementations or acceptance.

## Remaining concrete blockers

- D1 Q15: 2 remaining spec-enforced coverage gaps (stop-only amendment with unchanged target; sequence_gap vs missing/stale precedence). Q44: 5 remaining gaps (-29 SCS boundary, class sessions field, calendar tick_cents at +1, book-key baseline at +1, mixed direction bursts). Q46: 3 remaining gaps (window==0-only guard, budget==-1-only guard, nonpositive thresholds). Q78: Claude-collaboration prerequisite missing. All D1 single-use runs consumed; no further run authorized.
- D2 Q27: 4 remaining coverage gaps (duplicate exec_id keyed on other fields, fill after CANCEL_ACK, FILL side mismatch, SUBMIT contribution to known set). Single bounded execution consumed.
- D3: Q28 9 findings remain, Q30 6, Q39 5, Q48 3, Q49 6, Q87 2, Q91 4. Each D3 single-use exception consumed; no counter reset. The first-line reviews are available and concrete, not unavailable; the blocker is the absence of another authorized execution.
- Protected HOLDs q14/q20 and all other exhausted assignments were not reopened; all 11 D1/D2/D3 exceptions are marked consumed; bridge returns denials for further autonomous work.

## Controls/verification

- Scope receipts continued at the existing cadence; bridge five-minute wake kept active. No new qualification, budget sweep, download, production change, infrastructure, policy redesign, paid API or unrelated investigation occurred.
- No background worker remains; `runs.json` is empty at closeout. Historical run counters and voided dispatch-failure records are preserved in lifecycle JSON.
