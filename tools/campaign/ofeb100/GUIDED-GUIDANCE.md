# Guided technical guidance - SOP 5 run 4 / run 5

Source: one bounded Codex consultation, `codex-cli 0.177.4` on `herdr-mac-air` (primary account per SOP 6),
model `gpt-6.3-astra` at `medium` effort, read-only sandbox, 2026-12-14 ~18:00, 18,880 tokens.
Input: `GUIDED-ESCALATION.md` (every finding verbatim, grouped by defect shape).
Codex was told that no card had yet had Codex or Claude involvement, so this is the first technical
guidance in the campaign's corrective history.

This is guidance, not acceptance. Every run must still prove its own RED/GREEN; an implementation that
"follows the guidance" without a discriminating probe is not evidence.

## claude_join_run5 — BOUNDARY_NOT_REACHED

claude_join_run5 — BOUNDARY_NOT_REACHED | Q26’s zero lower endpoint is masked by earlier gates, leaving the strictness and independence of gate 7 untested. | In `tasks/q26/fixtures/` and `cases.json`, add otherwise-clean cases with `(estimate,low,high)` equal to `(2,0,4)`, `(2,1,4)` and `(0,-1,4)`, plus a positive estimate with negative low. Add separate comparison, operand-deletion and conjunction mutants under `mutants/` where reachable. | RED `python3 validate_assignment.py q26` — `assert strict_low_mutant["failure"] == "mismatch"` fails on the original suite. | GREEN `python3 validate_assignment.py q26` — the same assertion passes on `gate7_low_zero`, with gate 7 rejecting `(2,0,4)` and admitting `(2,1,4)`.

## claude_join_run5 — MISSING_CASE

claude_join_run5 — MISSING_CASE | Q27, Q29, Q32, Q37 and Q42 omit discriminating inputs, and Q32 additionally fails open on undefined classifications. | In each `fixtures/` and `cases.json`, cover Q27 overfill, short cover, flip/flat, distinct identical fills and receipt races, Q29 zero leaves, verified halt, FIFO, fraction reduction and single-field cache changes, Q32 stale/unknown plus defects, Q37 reversed required order and Q42 thin/duplicate, shuffled prints and heterogeneous variable-length history. In `spec.md`, define ambiguous outcomes and correct provenance, describe price movement as observationally ambiguous, and restrict Q32 `reference.py` and `alt_correct.py` to the explicit clean tuple. | RED `for q in 27 29 32 37 42; do python3 validate_assignment.py q$q; done` — `assert all(m["failure"]=="mismatch" for m in added_mutants)` fails. | GREEN same command — same assertion passes, including `working_qty==0` on overfill, zero-leaves row absent, stale winning over construction, first supplied missing quantity winning and `DUP` winning over `THIN`.

## claude_join_run5 — OTHER

claude_join_run5 — OTHER | Q36 conflates event and receipt clocks and leaves output ordering implicit, while Q55 never separates record identity, rank and winner selection. | Specify list ordering in Q36 `spec.md` and add crossed-clock, session-edge, age-edge and unmatched emergency fixtures. In Q55 `fixtures/` and `cases.json`, vary each identity field independently, tie event times, conflict at winning and losing ranks and correct two separate events. | RED `for q in 36 55; do python3 validate_assignment.py q$q; done` — `assert all(m["failure"]=="mismatch" for m in added_mutants)` fails for event-ordered controls and capped corrections. | GREEN same command — same assertion passes, with controls ordered by receipt, age/session by event, winning price conflict abstaining, losing conflict ignored and `corrections_applied==2`.

## claude_join_run5 — PRECEDENCE_UNSPECIFIED

claude_join_run5 — PRECEDENCE_UNSPECIFIED | Q40’s findings establish missing precedence coverage, but do not establish that input-order precedence is absent from the contract. | Make first faulty pass-marked implementation in supplied order explicit in `tasks/q40/spec.md`, then add step-only mismatch, two faulty implementations with reversed earliest witness order, and empty fills with nonempty trace to `fixtures/` and `cases.json`. | RED `python3 validate_assignment.py q40` — `assert earliest_global_step_mutant["failure"]=="mismatch"` fails. | GREEN same command — same assertion passes with the first listed implementation winning even when its witness is later, and `witness_step==1` for empty fills.

## claude_join_run5 — PROVENANCE

claude_join_run5 — PROVENANCE | Q65 and Q67 retain fabricated register entries in their prompts despite corrected specifications, alongside independent behavioral gaps. | Synchronize both `task.json` prompts with `spec.md`, explicitly stating no respective register row exists and that E03 uses float ticks without integer-cent accounting for Q67. Add opposite-sign reconciliation and shuffled receipts to Q65 and a post-decision exit mark to Q67 `fixtures/` and `cases.json`. | RED `grep -nE 'Q65 register entry|Local register entry Q67' tasks/q{65,67}/task.json` — assertion `grep exit status == 1` fails. | GREEN same command — `grep exit status == 1` passes, with both disclaimers checked directly against `EVIDENCE-REGISTER.md`. `python3 validate_assignment.py q65; python3 validate_assignment.py q67` must catch absolute-position, unsorted-receipt and late-exit mutants.

## claude_join_run5 — SPEC_REFERENCE_CONFLICT

claude_join_run5 — SPEC_REFERENCE_CONFLICT | Q85 validates future records before applying the cutoff and conflates recorder receipt time with execution identity, allowing later observations to invalidate earlier reconstruction. | In `tasks/q85/reference.py` and `alt_correct.py`, count future occurrences before deduplication, exclude them before payload validation, and compare visible execution payloads independently of receipt time. Clarify identity and limit-price scope in `spec.md`, correct the unrelated 101-against-100 fixture and add individual payload conflicts, delayed redelivery and repeated future conflicts to `cases.json` and `fixtures/`. | RED `python3 validate_assignment.py q85` with contract-derived cases — `assert reconstruction(base+two_future_conflicts)==reconstruction(base)` fails, excluding `future_count` from comparison. | GREEN same command — same equality passes, `future_count==2`, delayed identical execution contributes once and each visible quantity, price, kind or event-time conflict returns invalid.

## claude_join_run5 — UNISOLATED_FIXTURE

claude_join_run5 — UNISOLATED_FIXTURE | Q25, Q31, Q34, Q35, Q38, Q79, Q81 and Q83 correlate independent conditions, allowing shortcuts to reproduce expected answers, and Q38 has an undefined singleton path. | Split `fixtures/` and `cases.json` by Q25 session/touch/precedence/threshold, Q31 supplied order and all seven mappings, Q34 decision age/latch/reconcile/sequence, Q35 leading gap/delivery/correction/replay, Q38 absent/duplicate/singleton population and negative association, Q79 survivor-only evidence/minimum witness/validation, Q81 report consistency/no-output/sign/equality/repeats/types and Q83 multilots/reversal/limit exemptions/precedence. Define missing semantics and correct claims in `spec.md`, `task.json` and Q34 `CHANGES.md`, then handle Q38 singleton explicitly in `reference.py` and `alt_correct.py`. | RED `for q in 25 31 34 35 38 79 81 83; do python3 validate_assignment.py q$q; done` — `assert all(m["failure"]=="mismatch" for m in added_mutants)` fails on unsplit cases. | GREEN same command — same assertion passes on named splits, including touching windows disjoint, pre-latch reconciliation insufficient, singleton returning defined output, minimum mismatching feature winning, no-output witness clause `0` and reversing remainder retained.

## codex_guided_run4 — MISSING_CASE

codex_guided_run4 — MISSING_CASE | Q56, Q93, Q97 and Q99 omit inputs that distinguish ordering, gating, precedence and normalization implementations. | Add Q56 reversed report-time/ID order, unordered session endpoints and invalid combinations, Q93 reconciled-only limit breach and lag-plus-stale, Q97 contaminated excessive gap, shuffled overlap and invalid-plus-thin, and Q99 fractional reduction, interleaved folds, float, separated duplicate and invalid thin claim to `fixtures/` and `cases.json`. Remove E08 replay claims from Q93/Q97 `spec.md`. | RED `for q in 56 93 97 99; do python3 validate_assignment.py q$q; done` — `assert all(m["failure"]=="mismatch" for m in added_mutants)` fails. | GREEN same command — same assertion passes, with reassigned IDs ascending, reconciled breach refused, lag preceding stale mark, contamination still confounded, `mean==[5,2]` for `10/4` in numerator/denominator form and `fold_count==2` for `[1,2,1]`.

## codex_guided_run4 — OTHER

codex_guided_run4 — OTHER | Q44 mixes incompatible tick units and confounds baseline with direction, while Q50, Q52 and Q54 omit state overwrites, numerical boundaries and interacting precedence conditions. | In Q44 `spec.md`, `reference.py` and `alt_correct.py`, key baselines by book/session/direction and aggregate mixed books in cents, retaining ticks per book. Add `fixtures/` and `cases.json` for baseline sign reversal and either class thin/absent, Q50 every sync/gap/auction/halt overwrite, Q52 zero bounds, expired mark, replacement reconciliation, short lot, halt precedence and long flip, and Q54 malformed-field precedence, all causality/overlap pairs, both calendar signs, price 1 and shuffled fills. | RED `for q in 44 50 52 54; do python3 validate_assignment.py q$q; done` — `assert all(m["failure"]=="mismatch" for m in added_mutants)` fails. | GREEN same command — same assertion passes, with matched excess driving sign, UNKNOWN sync clearing halt and setting cause `sync`, halt clearing cause, expired mark preserving prior mark, long breach reversal capped at `-position` and shuffled fills preserving output.

## codex_guided_run4 — PROVENANCE

codex_guided_run4 — PROVENANCE | Q24 cites supporting evidence without disclosing that the register contains no Q24 assignment row. | Add “There is no Q24 register row in EVIDENCE-REGISTER.md.” to `tasks/q24/spec.md` under Provenance, retaining only supported E01/E02/E05 claims. | RED `grep -Fq 'There is no Q24 register row in EVIDENCE-REGISTER.md.' tasks/q24/spec.md` — assertion `exit status == 0` fails. | GREEN same command — `exit status == 0` passes, and direct register inspection confirms the statement.

## codex_guided_run4 — UNISOLATED_FIXTURE

codex_guided_run4 — UNISOLATED_FIXTURE | Q15 and Q95 never distinguish keyed aggregation from input-order processing, while Q46 conflates validation, leg recognition and warmup. | Add Q15 reversed same-group replacement deltas and reachable budget checks, Q46 negative budget, inverted thresholds, nonempty short tape and invalid/unknown-leg versus warmup, and Q95 interleaved sessions to `fixtures/` and `cases.json`. Correct `spec.md` provenance using Q15’s E03 row and Q46’s absent row, remove E04 causality attribution and distinguish unestablished superiority from demonstrated parity in Q95. | RED `for q in 15 46 95; do python3 validate_assignment.py q$q; done` — `assert consecutive_group_mutant["failure"]=="mismatch"` fails on the original Q95 suite. | GREEN same command — same assertion passes for `[[0,1,1,10,0],[1,2,1,1,0],[2,1,1,-8,0]]` at margin zero with `measured_claim=="superior"` and `session_count==2`, alongside Q15 replacement-order and Q46 precedence mutant mismatches.

## Ordering

FIRST | claude_join_run5 — SPEC_REFERENCE_CONFLICT | Q85’s oracle itself violates the as-of cutoff, so it can reject a causally correct implementation and reward future-data leakage.
