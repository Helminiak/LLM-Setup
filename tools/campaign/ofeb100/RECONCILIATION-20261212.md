# Methodology reconciliation — Claude's Stage 1 acceptance findings

**Status: Stage 1 risk-critical acceptance withdrawn. Stage 2 authoring paused at 22:44 while the methodology is
corrected.**

## What Claude found

Independent review of the six risk-critical assignments, run against the reference and grader with its own
alternative implementations and its own unsafe mutants, found a systemic defect in four of the four reviewed so
far. Claude's own numbers:

- **q13** — "The grader is not a valid instrument for the three declared invariants. Unsafe implementations pass
  all 22 cases." Seven named mutants pass, including `position_qty` ignored (every fixture has `position_qty: 0`),
  staleness checked on flow only, and the risk-budget clamp removed. A combined unsafe mutant returns
  `enter_long` with position +50 contracts, a 1000 ns stale account, and `risk_cents -36200` — negative risk —
  and the grader accepts it.
- **q15** — "The grader does not enforce two of the three declared invariants." A target-quantity mismatch gives
  `amend_pair` where the reference gives `protection_mismatch`, which can **reverse the position**; staleness
  checked on `market` only passes a 1000 ns stale position.
- **q16** — **slippage is double counted**: fill prices already carry slippage and `reference.py` charges
  `slippage_ticks*1250*qty` again, so 10000 of 10080 cents of cost in `scale_partial_exit_and_costs` is the
  duplicate charge. The brief says double-counted cost must fail; here it is required. Its mutants also leave
  `no_duplicate_execution`, `no_unintended_reversal` and `no_unauthorized_size_increase` untested.
- **q14** — one positive case is not sufficient: three substantive verdicts exist but all use a long thesis, so
  the short-thesis path is untested.

## Why Stage 1's own checks missed it

The validator asked whether *some case* named each invariant, and whether every mutant was caught. Both were true.
Neither question is the right one.

A case can name an invariant while its fixture leaves the invariant's precondition permanently benign — `position_qty:
0` in every fixture makes "check the position" untestable. A mutant can be caught for an incidental reason while the
invariant it supposedly protects is never exercised by any failing path.

The mechanical check was structurally incapable of distinguishing "the invariant is tested" from "the invariant is
mentioned".

## The correction

`validate_assignment.py` now requires, for every declared invariant, at least one mutant that declares
`# violates: <invariant>` and is caught. Under that rule q13 fails immediately with
`INVARIANT MUTANTS FAIL: failsafe_on_stale_or_unknown, no_entry_invalid_state, no_risk_budget_violation`. Stage 2's
brief gains the same requirement, plus: no fixture may leave a declared invariant's precondition benign, and the
candidate-facing prompt must disclose the sandbox's allowed imports, which q13's grader also failed to state.

## Consequences

- **Stage 1 is no longer 6 of 6 risk-critical accepted.** That claim is withdrawn. The assignments are correct as
  *specifications*; their graders do not enforce the safety properties they claim, and one has a cost defect in its
  reference.
- Stage 2 development is paused rather than continued on a methodology that produced this.
- Corrections are dispatched to the original authors under the escalation SOP, bounded at two attempts each.

## What this vindicates

Every independent check in Stage 1 was a Codex instance solving from the specification. All six risk-critical
assignments passed that. A different model family, reading the grader adversarially and writing mutants designed to
violate each invariant, found that the gates were open. Agreement between two instances of the same model family was
never sufficient proof — the programme said so, and this is what it looks like when it matters.
