# q22 — a nominal confidence level needs a supportable inferential step

## Objective

The candidate audits a study that reports a confidence level. The task is not to recalculate a confidence interval
from hidden observations; it is to identify the first unsupported inferential step in the declared design and state
the evidence required to repair it. This is distinct from q21: q21 decides whether a positive result supports a
conclusion, while q22 audits whether the study's confidence claim is methodologically supportable at all.

## Provenance

- E04 is reused directly: definitions are frozen before validation/holdout access; the F4 screen requires at least
  30 independent pooled events and six sessions, positive leave-one-session-out performance, session-block
  bootstrap uncertainty, and Benjamini–Hochberg correction across tested hypothesis/stop pairs.
- E03 supplies the meaning of an independent labelled event and the fact that costs and the outcome horizon are
  fixed by the outcome labeller before evaluation. This task receives only counts and the already reported interval.
- The payload schema, precedence, exact remediation vocabulary, and confidence claim are `[OWNER]` synthetic
  contract fields. A nominal 95% claim is not treated as a market fact.

## Contract and precedence

The exact API, strings, integer basis-point encoding, and interval encoding are in `task.json`. The first failed
step wins in this order: FROZEN_DEFINITION_GATE, SESSION_SAMPLE_FLOOR, EVENT_SAMPLE_FLOOR, DEPENDENCE_MODEL,
LEAVE_ONE_SESSION_OUT_STABILITY, MULTIPLE_TESTING. A clean study returns NONE/NONE. The claimed confidence value
is copied as integer basis points; printing an interval does not make the claim identified. `reported_interval_ticks`
is always a two-element inclusive integer-tick list, with no empty-set behavior in the valid input contract.

## Boundaries

- `[EXCHANGE]` ES contract ticks and cents are not converted or asserted here.
- `[OWNER]` all fields, thresholds, fixed precedence, output labels, and the synthetic claim are owner-defined
  interface rules. `SESSION_BLOCK` is the required analysis encoding for this task, not an assertion about a vendor.
- `[ESTABLISHED]` the dependence, leave-one-session-out, multiple-testing and freeze requirements are methodology
  requirements established by E03/E04 and BASELINE.md.
- `[EMPIRICAL]` no new measurement is made; no observed market sample is embedded in the fixtures.
- `[HYPOTHESIS]` any claim that an order-flow pattern is profitable or causal is outside the scored interface.
  `[VENDOR]` Flow42, TTW, Rithmic, NinjaTrader and MDP behavior are out of scope.

## Safety invariant and arithmetic

`failsafe_on_stale_or_unknown` means that a study with an unsupported inferential step cannot pass through as a
supported confidence claim merely because it supplies a percentage and interval. The boundary and interaction
cases exercise this rule. Counts, basis points, and ticks are integers; no floats or empty distributions are used.
