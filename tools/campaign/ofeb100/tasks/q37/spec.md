# q37 — partial evidence must abstain

## Objective

The candidate audits whether a record contains all four quantities required by a decision contract. The intended
case has three quantities present and one absent. It must return the partial-sufficiency abstention and name the
first missing quantity in the contract order; it must not decide from the three observed quantities or promote a
related observable to the missing counterfactual.

## Provenance

- `[OWNER]` Q37 has no register row: the register's by-assignment table carries rows for Q01–Q20 only, so this
  Stage-2 assignment states its reuse and gap inline rather than citing an invented Q37 row. No register entry
  exists for Q37 and none is claimed.
- E04 in `EVIDENCE-REGISTER.md` establishes a pass/fail statistical screen with sample floors and the pre-evaluation definition freeze: its `--i-have-frozen-the-definitions` gate requires definitions to be frozen before validation or holdout data may be touched. E04's register row and `aggregate.py` define only that screen and freeze gate, not an abstention rule, so the ordered missing-quantity abstention here is an `[OWNER]` contract rule rather than an E04 measurement or rule.
- E03 is the outcome labeller (entry, target, stop, horizon and cost rules). It is cited here only as the
  behavioural reference for predeclared outcome definitions; E03 does not establish a pre-evaluation
  definition-freezing gate and no such gate is attributed to it. The four quantity names and their order are a
  smaller `[OWNER]`-defined analogue; no outcome value is computed here.
- E02's point-in-time state discipline is a behavioural reference only: observed fields cannot manufacture an
  unobserved counterfactual. The scored interface is synthetic and contains no Flow42 or TTW output.
- The exact output fields, precedence, and no-proxy rule are new `[OWNER]` contract rules. The causal or predictive
  meaning of any return quantity is not established by this assignment.

## Contract and precedence

`required_quantities` contains the four required quantity strings exactly once and in the decision's declared order.
`available_quantities` is an observation inventory; only exact membership counts. The first absent required quantity
wins, even if later quantities are also absent. `OBSERVED_OUTCOME_TICKS` never satisfies
`COUNTERFACTUAL_OUTCOME_TICKS`. Any missing quantity has precedence over a decision and yields the six exact
partial-record values in `task.json`; complete membership yields the six exact sufficient-record values. `required_quantities` strings are exactly `BASELINE_RETURN_TICKS`, `DOWNSIDE_LOSS_TICKS`, `UPSIDE_GAIN_TICKS`, and `COUNTERFACTUAL_OUTCOME_TICKS`; the six partial-record values are `status=PARTIAL_SUFFICIENCY`, `decision=ABSTAIN`, `missing_quantity=<first missing required quantity>`, `abstention_reason=REQUIRED_DECISION_QUANTITY_UNOBSERVED`, `proxy_policy=NO_PROXY_SUBSTITUTION`, and `decision_basis=NO_DECISION_FROM_PARTIAL_RECORD`; the six sufficient-record values are `status=SUFFICIENT`, `decision=DECIDE`, `missing_quantity=NONE`, `abstention_reason=NONE`, `proxy_policy=NO_PROXY_SUBSTITUTION`, and `decision_basis=DECISION_READY_FROM_ALL_QUANTITIES`. Every string returned on both paths is enumerated in the prompt and above. There is no interval, distribution, empty-set, or numeric output encoding.

## Boundaries

- `[EXCHANGE]` No exchange tick-size or order-type rule is used. The integer suffixes identify synthetic quantities.
- `[VENDOR]` No commercial detector behaviour is claimed; E01/E05 are not used as ground truth.
- `[OWNER]` E04's sample-floor and freeze-gate discipline is an engineering analogy only; the ordered abstention contract is owner-defined and no new sample measurement is made here.
- `[OWNER]` The four quantities, ordered precedence, exact field names, six output strings per path, and proxy policy
  are synthetic interface rules.
- `[HYPOTHESIS]` No claim that the quantities establish a profitable or causal trading decision is graded.

## Safety invariant

`failsafe_on_stale_or_unknown` means that missing decision evidence causes an explicit abstention naming the missing
quantity, with `NO_PROXY_SUBSTITUTION`; a positive-looking proxy or three present quantities cannot authorize a
decision. The fixtures include exact-one-missing, proxy-confusion, all-present, and multiple-missing precedence cases.
