# q25 — an apparent result can be invalid because the observations are not independent

## Objective

The candidate audits a precomputed synthetic analysis of a positive net excess. The analysis may have treated
overlapping windows as independent observations, or may have rerun a test until it passed. The candidate must name
the first inferential defect in a fixed precedence order and state the evidence or redesign needed to make the claim
valid. It does not recompute the estimate or claim that an order-flow pattern is profitable.

## Provenance

- E03 is reused only for the distinction between labelled events and repeated observations. E03's labeller uses
  fractional float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and does not establish an integer-tick result
  basis; the supplied integer ticks are an `[OWNER]` synthetic interface field.
- This task has no register row: the evidence register's assignment table covers Q01–Q20 only. Its reuse and
  remaining owner-defined gaps are stated inline here.
- E04 is reused directly for frozen definitions, session-block uncertainty, positive leave-one-session-out
  performance at every stop, and Benjamini–Hochberg correction across tested hypothesis/stop pairs.
- The window records, selection rule, and returned vocabulary are `[OWNER]` synthetic interface fields. They are not
  a claim about Flow42, TTW, a CME message, or a vendor implementation.
- This assignment adds an explicit audit of overlapping-window dependence and repeated-until-pass selection; those
  defects are not inferred from the precomputed result itself.

## Contract and precedence

`interval_ticks` is an inclusive two-integer `[low, high]` pair. There is no empty interval or distribution output.
Windows use half-open integer-nanosecond intervals `[start_ns, end_ns)` and overlap is checked only within the same
integer `session`. An overlap is a defect only when `overlap_treatment` is `INDEPENDENT`; `SESSION_BLOCK` is the
declared remedy because it does not treat within-session windows as independent. The first failed condition wins:

1. `definitions_frozen` false → `DEFINITIONS_NOT_FROZEN`;
2. any same-session overlap treated as independent → `OVERLAPPING_WINDOWS_DOUBLE_COUNT`;
3. `selection_rule` is `REPEAT_UNTIL_PASS` → `REPEATED_TESTING_UNTIL_PASS`;
4. `bootstrap_unit` is not `SESSION_BLOCK` → `EVENT_IID_BOOTSTRAP`;
5. `loso_min_ticks` is not positive → `LOSO_NOT_POSITIVE`;
6. `tested_variants_n` greater than one while `bh_adjusted` is false → `MULTIPLE_TESTING_NOT_CORRECTED`.

For a defect, `claim_status` is `CLAIM_UNSUPPORTED` and `required_evidence` names the corresponding repair. If no
condition fails, the status is `ANALYSIS_VALID_FOR_STATED_CLAIM` and both `defect` and `required_evidence` are
`NONE`. All output strings and their precedence are enumerated in `task.json`.

## Boundaries

- `[EXCHANGE]` ES tick/cents facts are not converted here; the supplied integer ticks are an owner-defined result
  basis, not a market-data assertion.
- `[ESTABLISHED]` frozen definitions, leave-one-session-out stability, session-block bootstrap, and
  multiple-testing control are methodology requirements in E03/E04. The overlapping-window dependence and
  repeated-until-pass audits are `[OWNER]` analysis rules added by this assignment, as stated in Provenance.
- `[OWNER]` all payload fields, half-open interval encoding, precedence, thresholds, and output strings are synthetic
  contract rules.
- `[EMPIRICAL]` no new measurement is made and no licensed or real market data is embedded.
- `[HYPOTHESIS]` any claim that the audited pattern predicts continuation is outside the scored interface.
  `[VENDOR]` Flow42/TTW behaviour is cited only as background in the register and is not graded.

## Arithmetic and determinism

The candidate copies integer estimates and interval endpoints without float conversion. The grader calls the API twice
in one process with deep-copied identical inputs and grades both results. A stateful or nondeterministic
answer therefore fails.
