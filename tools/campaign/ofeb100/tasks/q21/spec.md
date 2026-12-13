# q21 — a positive result can support, or merely coexist with, a conclusion

## Objective

The candidate audits an already computed integer-tick result against the predeclared research screen. It must
separate a point estimate from the uncertainty around it and distinguish a randomized stated estimand from an
observational association. A positive estimate with a crossing interval is not evidence that supports the claimed
conclusion; it coexists with it. A complete output is a dictionary, not prose.

## Provenance

- E03 is reused for the direction-matched baseline and the idea that the result is a net outcome after the stated
  entry, stop/target, horizon and cost model. The fixture supplies the already computed excess, so no vendor or
  market reconstruction is graded.
- E04 is reused directly for the minimum of 30 independent events, six sessions, 70% session sign consistency,
  positive leave-one-session-out minimum, the frozen-definition gate, and Benjamini–Hochberg correction when more
  than one hypothesis is tested. Session-block confidence intervals are represented by the supplied integer-tick
  interval; this assignment audits its interpretation rather than resampling it.
- The synthetic input and output vocabulary are `[OWNER]` contract fields. The conclusion that an association
  establishes a causal result is a `[HYPOTHESIS]` under audit, not a claim about ES.

## Contract and precedence

The exact API, fields, strings, and integer interval encoding are in `task.json`. The six screen failures are
reported in the fixed limitation order. Any of those failures produces `INSUFFICIENT_EVIDENCE`, even if the point
estimate and interval look positive. With a passing screen, a non-positive estimate produces
`DOES_NOT_SUPPORT_CONCLUSION`; a zero-containing inclusive interval produces `COEXISTS_WITH_CONCLUSION`; an
observational positive result also produces `COEXISTS_WITH_CONCLUSION`; only a randomized positive result whose
interval excludes zero produces `SUPPORTS_CONCLUSION`. The limitation list is empty only when none of its listed
conditions applies. `interval_ticks` is always a two-element `[min, max]` integer list; no empty interval or
distribution is accepted.

## Boundaries

- `[EXCHANGE]` ES tick and cents facts are not used in the returned calculation; no price or money conversion is
  asserted.
- `[OWNER]` all payload fields, the 30-event and six-session gates, the 70% comparison, the integer-tick interval,
  the exact strings, and the precedence are synthetic interface rules.
- `[ESTABLISHED]` uncertainty, multiple-testing correction, causal timing and observational-versus-randomized
  identification are methodology requirements reflected in E03/E04 and BASELINE.md.
- `[HYPOTHESIS]` any claim that a particular order-flow pattern predicts or causes continuation is outside the
  scored interface. `[VENDOR]` behaviour, MDP tags, Rithmic, NinjaTrader and Flow42 detector truth are out of scope.

## Safety invariant and arithmetic

`failsafe_on_stale_or_unknown` means that an incomplete or failed screen is reported as `INSUFFICIENT_EVIDENCE`,
never promoted to support by a positive point estimate. The mutant and boundary cases exercise this invariant.
All arithmetic is integer arithmetic; no floats, files, network access, or real data are needed.
