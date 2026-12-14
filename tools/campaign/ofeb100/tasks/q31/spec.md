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
- [OWNER] No evidence-register Q-row exists for Q31: the register's assignment table (`EVIDENCE-REGISTER.md`
  section 2) has rows for Q01–Q20 only; no row is invented for Q31 and reuse and gap are stated inline here.
- E08 establishes 73% paired ID coverage: 73% of TRADE records carry aggressor and passive order IDs, and
  `execution_start/end` groups aggressor orders; it does not establish an order-type flag. Q06 documents the absent
  order-type flag (MBO carries no order-type flag, so true stop orders cannot be identified). The fixtures abstract
  that boundary as owner-defined measurement names and do not contain licensed market data.
- The payload inventory, first-missing precedence, abstention output, and distinguishing measurements are
  `[OWNER]` interface rules. The causal claim about absorption is `[HYPOTHESIS]`, not a graded market truth.

## Contract and precedence

`required_quantities` is ordered. The first member absent from `available_quantities` wins, even if a later required
quantity is also absent. Any missing member produces `status=ABSTAIN`, the missing quantity, and
`REQUIRED_QUANTITY_UNOBSERVED`; otherwise the result is `TESTABLE` with `NONE` for the missing and abstention
fields. `TESTABLE` means only that every quantity in the caller-supplied `required_quantities` list is present in
`available_quantities`; it does not assert that the causal hypothesis is identified, that the supplied list is
sufficient, or that the causal claim is true. `proxy_policy` is always `NO_PROXY_SUBSTITUTION`. The complete string vocabulary and the mapping from a
missing quantity to a distinguishing measurement are in `task.json`; no other strings are accepted.

There is no interval or distribution output. All inputs and quantities are symbolic contract fields; no numeric
conversion is performed. The grader calls the API twice in one process and checks both return values.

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
being replaced by a proxy. Absence from `available_quantities` is the contract's sole representation of stale or
unknown evidence; no timestamped staleness field exists. The missing-quantity cases and the exact one-missing
boundary case exercise it.
