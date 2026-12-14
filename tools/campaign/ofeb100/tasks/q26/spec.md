# q26 — a holdout result cannot justify the selection that produced it

## Objective

The candidate audits a precomputed synthetic holdout claim. It must identify whether the retained result was selected
after looking at the holdout, or whether the claimed universe contains only entities that survived until the endpoint.
Those are distinct selection failures: the first contaminates the out-of-sample estimate, while the second changes the
estimand by excluding entities that failed or disappeared. The candidate must name the selection step and state the
evidence required for the claim to be credible.

## Provenance

- E04 is reused for the frozen-definitions gate, positive leave-one-session-out performance, session-block
  uncertainty, and multiple-testing correction. E03 is reused only as the outcome labeller (entry timing, target,
  stops, horizon, round-trip cost); it does not establish discovery/holdout selection timing or the distinction
  between a predeclared outcome and one chosen after observing outcomes. That selection-timing distinction is an
  `[OWNER]` synthetic interface rule.
- This task has no register row: the evidence register's assignment table covers Q01–Q20 only. Its reuse and
  remaining owner-defined gaps are stated inline here.
- E07's 55 discovery / 74 holdout separation is binding context: holdout observations cannot be consumed to choose a
  retained definition or universe.
- The selection timing, universe labels, and output vocabulary are `[OWNER]` synthetic interface fields. They do not
  assert vendor behaviour or a market law.
- This assignment adds an explicit audit of post-holdout selection and survivor-only universes; q25 instead audits
  dependence and repeated testing within an analysis.

## Contract and precedence

`interval_ticks` is always an inclusive two-integer `[low, high]` pair copied from the payload; no empty interval or
distribution is accepted. The selection step is reported in this fixed order:

1. `selection_timing` is `AFTER_HOLDOUT` → `HELDOUT_RESULT_SELECTION`, requiring
   `FREEZE_SELECTION_BEFORE_HOLDOUT_AND_RETEST_ON_UNTOUCHED_HOLDOUT`;
2. otherwise `universe_definition` is `SURVIVORS_AT_END` → `SURVIVOR_BIASED_UNIVERSE`, requiring
   `INCLUDE_ALL_ENTRY_ELIGIBLE_ENTITIES_AND_TRACK_NON_SURVIVORS`;
3. otherwise `definitions_frozen_before_holdout` false → `DEFINITIONS_NOT_FROZEN`, requiring
   `FREEZE_DEFINITIONS_BEFORE_HOLDOUT_ACCESS`;
4. otherwise `bootstrap_unit` not `SESSION_BLOCK` → `EVENT_IID_BOOTSTRAP`, requiring
   `RECOMPUTE_WITH_SESSION_BLOCK_BOOTSTRAP`;
5. otherwise `loso_min_ticks <= 0` → `LOSO_NOT_POSITIVE`, requiring `REPORT_POSITIVE_LOSO_AT_EVERY_STOP`;
6. otherwise more than one tested variant with `bh_adjusted` false → `MULTIPLE_TESTING_NOT_CORRECTED`,
   requiring `APPLY_BH_ACROSS_ALL_TESTED_VARIANTS`;
7. otherwise `estimate_ticks <= 0` or `ci95_ticks[0] <= 0` → `NON_POSITIVE_HOLDOUT_EXCESS`, requiring
   `REPORT_POSITIVE_HOLDOUT_EXCESS_WITH_CI_EXCLUDING_ZERO`.

If all conditions pass, the status is `CLAIM_SUPPORTED_FOR_STATED_UNIVERSE` and both `selection_step` and
`required_evidence` are `NONE`. Every accepted string is enumerated in `task.json`, and the
precedence resolves the case where both holdout selection and survivor bias are present.

## Boundaries

- `[EXCHANGE]` ES tick/cents facts are not used; integer ticks are only the supplied synthetic result basis.
- `[ESTABLISHED]` discovery/holdout separation, frozen definitions, session-block bootstrap, LOSO stability, and
  multiple-testing correction are methodology requirements from E04/E07 and the acceptance standard; E03 is the
  outcome labeller only and does not establish selection timing.
- `[OWNER]` all payload fields, selection labels, universe labels, integer interval encoding, precedence, and repairs
  are synthetic interface rules.
- `[EMPIRICAL]` no new measurement is made; the fixtures contain no real or licensed data.
- `[HYPOTHESIS]` a positive holdout estimate is not evidence of an ES market law. `[VENDOR]` Flow42/TTW behaviour is
  outside the scored interface.

## Arithmetic and determinism

The candidate must preserve integer values and must not turn a point estimate into a claim of validity. The grader
calls the API twice in one process on deep-copied identical inputs and grades both results.
