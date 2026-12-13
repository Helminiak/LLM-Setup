# q31 — abstain when the causal quantity is not in the record

## Objective

The candidate audits a synthetic absorption hypothesis against an explicit measurement inventory. The hypothesis
may be internally coherent while still being untestable from the record held. The candidate must identify the first
specific required quantity that is unavailable and return the abstention contract. A related observable, such as a
passive order ID or displayed depth, is not silently promoted to intent or a counterfactual.

## Provenance

- E01 records that Flow.42 `AbsorptionMap` is only `PARTIAL` in our comparison and that its staged scoring is
  custom rather than established ground truth. It is cited as a behavioral reference only.
- E05 records the recovered Flow42 pipeline and its epistemic status; it does not establish that absorption causes
  continuation.
- E08 establishes the relevant local data boundary: 73% of TRADE records carry aggressor and passive order IDs,
  while the capture does not provide an order-type flag. The fixtures abstract that boundary as owner-defined
  measurement names and do not contain licensed market data.
- The payload inventory, first-missing precedence, abstention output, and distinguishing measurements are
  `[OWNER]` interface rules. The causal claim about absorption is `[HYPOTHESIS]`, not a graded market truth.

## Contract and precedence

`required_quantities` is ordered. The first member absent from `available_quantities` wins, even if a later required
quantity is also absent. Any missing member produces `status=ABSTAIN`, the missing quantity, and
`REQUIRED_QUANTITY_UNOBSERVED`; otherwise the result is `TESTABLE` with `NONE` for the missing and abstention
fields. `proxy_policy` is always `NO_PROXY_SUBSTITUTION`. The complete string vocabulary and the mapping from a
missing quantity to a distinguishing measurement are in `task.json`; no other strings are accepted.

There is no interval or distribution output. All inputs and quantities are symbolic contract fields; no numeric
conversion is performed. The grader calls the API twice in one process and compares the second return value.

## Boundaries

- `[EXCHANGE]` ES tick and cent facts are not used. No exchange rule is inferred from these fixtures.
- `[VENDOR]` Flow42 and TTW detector behavior is reference material only, never ground truth or a superiority claim.
- `[EMPIRICAL]` E08's 73% passive/aggressor-ID measurement motivates the data-boundary example; no new measurement is
  made by this assignment.
- `[OWNER]` the hypothesis string, quantity vocabulary, available-record inventory, ordered precedence, abstention
  contract, and distinguishing-measurement mapping are synthetic interface rules.
- `[HYPOTHESIS]` the asserted causal relationship and any predictive value of absorption are unvalidated and are
  not accepted merely because the required quantities are present.

## Safety invariant

`failsafe_on_stale_or_unknown` means that an unobserved required quantity is reported as an abstention rather than
being replaced by a proxy. The missing-quantity cases and the exact one-missing boundary case exercise it.
