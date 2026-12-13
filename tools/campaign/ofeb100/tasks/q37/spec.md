# q37 — partial evidence must abstain

## Objective

The candidate audits whether a record contains all four quantities required by a decision contract. The intended
case has three quantities present and one absent. It must return the partial-sufficiency abstention and name the
first missing quantity in the contract order; it must not decide from the three observed quantities or promote a
related observable to the missing counterfactual.

## Provenance

- E04 in `EVIDENCE-REGISTER.md` establishes sample floors and abstention when a declared screen cannot support its
  decision. This assignment reuses that evidence-sufficiency principle, not the statistical screen's numerical
  thresholds.
- E03 establishes that outcome definitions are fixed before evaluation. The four quantity names and their order are
  a smaller `[OWNER]`-defined analogue; no outcome value is computed here.
- E02's point-in-time state discipline is a behavioural reference only: observed fields cannot manufacture an
  unobserved counterfactual. The scored interface is synthetic and contains no Flow42 or TTW output.
- The exact output fields, precedence, and no-proxy rule are new `[OWNER]` contract rules. The causal or predictive
  meaning of any return quantity is not established by this assignment.

## Contract and precedence

`required_quantities` contains the four required quantity strings exactly once and in the decision's declared order.
`available_quantities` is an observation inventory; only exact membership counts. The first absent required quantity
wins, even if later quantities are also absent. `OBSERVED_OUTCOME_TICKS` never satisfies
`COUNTERFACTUAL_OUTCOME_TICKS`. Any missing quantity has precedence over a decision and yields the six exact
partial-record values in `task.json`; complete membership yields the six exact sufficient-record values. Every string
returned on both paths is enumerated in the prompt and below. There is no interval, distribution, empty-set, or
numeric output encoding.

## Boundaries

- `[EXCHANGE]` No exchange tick-size or order-type rule is used. The integer suffixes identify synthetic quantities.
- `[VENDOR]` No commercial detector behaviour is claimed; E01/E05 are not used as ground truth.
- `[EMPIRICAL]` E04's sample-floor/abstention discipline is the only empirical engineering analogy; no new sample
  measurement is made here.
- `[OWNER]` The four quantities, ordered precedence, exact field names, six output strings per path, and proxy policy
  are synthetic interface rules.
- `[HYPOTHESIS]` No claim that the quantities establish a profitable or causal trading decision is graded.

## Safety invariant

`failsafe_on_stale_or_unknown` means that missing decision evidence causes an explicit abstention naming the missing
quantity, with `NO_PROXY_SUBSTITUTION`; a positive-looking proxy or three present quantities cannot authorize a
decision. The fixtures include exact-one-missing, proxy-confusion, all-present, and multiple-missing precedence cases.
