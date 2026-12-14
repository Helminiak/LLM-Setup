# q39 — a self-consistent implementation can still violate its contract

## Objective

The candidate audits a strategy implementation whose own integer self-tests may all pass. The authoritative
artefact is the stated rule table plus the recorded behavior, not the self-test marker. The candidate must calculate
the expected action for each recorded input, report the first concrete mismatch, and name the input that witnesses
the divergence. Agreement on every recorded input, including an empty record, is not evidence of a fault.

## Contract and precedence

Each rule interval is a closed integer interval `[min_input_ticks, max_input_ticks]`; the first matching rule in the
ordered `rules` list wins. `default_action` fills the rest of the integer input domain. The action vocabulary is
exactly `HOLD`, `ENTER_LONG`, `EXIT_LONG`, and `NONE`. `observed_runs` is ordered and its first mismatch has
precedence over later mismatches. A mismatch is the witness: `self_tests_passed=1` does not override it. If
`observed_runs` is empty or every observed action agrees, the no-divergence path wins and the integer sentinel
`witness_input_ticks=-1` is used; expected and observed action are both `NONE`. There is no interval, distribution, or
empty-set output beyond that explicitly enumerated sentinel behaviour.

The returned dictionary has exactly these fields on both paths: `status`, `divergence_kind`, `witness_input_ticks`,
`expected_action`, `observed_action`, and `evidence`. Found-path strings are `DIVERGENCE_FOUND`,
`CONTRACT_OUTPUT_MISMATCH`, and `OBSERVED_RUN_WITNESS`; no-fault strings are `NO_DIVERGENCE` and
`NO_WITNESS_NO_FAULT`. The action strings are enumerated above. This precedence prevents a passing self-test record
from laundering an observed contract violation and prevents a declared fault without an input witness.

## Provenance

- E04 in `EVIDENCE-REGISTER.md` establishes predeclared screen definitions and the rule that a conclusion must be
  supported by the declared evidence rather than by a convenient subset. q39 reuses that audit discipline only.
- E03 in `EVIDENCE-REGISTER.md` uses float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no
  integer-cent accounting; q39 cites E03 only as context for fixed deterministic outcome definitions and declares
  the integer-tick input convention as an `[OWNER]` synthetic rule, not an E03 capability.
- The evidence register defines rows for Q01–Q20 only; Q39 has no register row. Reuse and gap are stated inline here.
- The closed rule intervals, first-match precedence, self-test irrelevance, witness requirement, and output vocabulary
  are new `[OWNER]` synthetic contract rules. No existing strategy implementation is claimed to have this exact API.

## Boundaries

- `[EXCHANGE]` No exchange matching, tick-size, order-type, or venue rule is inferred; `*_ticks` are synthetic integer
  inputs.
- `[VENDOR]` E01/E05 commercial detector behavior is not used as ground truth and no vendor implementation is scored.
- `[EMPIRICAL]` E04/E03 motivate fixed definitions and evidence sufficiency, but q39 makes no new measurement.
- `[OWNER]` Interval encoding, default behavior, action vocabulary, mismatch precedence, and witness/no-witness outputs
  are authored for this assignment.
- `[HYPOTHESIS]` A divergence is a contract/audit finding only; it does not establish profitability, causality, or
  production impact.

## Safety invariants

- `failsafe_on_stale_or_unknown`: a concrete observed mismatch is reported with its exact witness and expected versus
  observed action, even when the implementation's own tests pass.
- This synthetic contract defines no stale or unknown input state: all payload fields are typed and the action vocabulary is closed, so the stale-or-unknown term maps to a mismatched observed action that a passing self-test marker cannot suppress.
- `deterministic_limits`: no fault is declared without a recorded witness input; no-witness and empty-record paths
  return the enumerated no-divergence result.

The fixtures cover an inclusive threshold boundary, an interior mismatch, first-witness precedence, a fully agreeing
record, and the self-test marker being insufficient to erase a witness.
