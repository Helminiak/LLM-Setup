# q21 — a positive result can support, or merely coexist with, a conclusion

## Objective

The candidate audits an already computed integer-tick result against the predeclared research screen. It must
separate a point estimate from the uncertainty around it and distinguish a randomized stated estimand from an
observational association. A positive estimate with a crossing interval is not evidence that supports the claimed
conclusion; it coexists with it. A complete output is a dictionary, not prose.

## Provenance

- No Q21 row exists in `EVIDENCE-REGISTER.md`; the register's Q-table covers Q01–Q20 only. Reuse and gap are
  stated inline here.
- E03 is reused for the direction-matched baseline and the idea that the result is a net outcome after the stated
  entry, stop/target, horizon and cost model. The fixture supplies the already computed excess, so no vendor or
  market reconstruction is graded. E03's float-tick costs and lack of integer-cent accounting are not reused here;
  this assignment asserts no cents or tick-value conversion.
- E04 is reused for the F4 screen ingredients: a minimum of 30 pooled independent events, events in at least six
  sessions, 70% session sign consistency, a positive leave-one-session-out minimum at every stop, and the
  frozen-definition gate. E04 computes and reports Benjamini–Hochberg adjusted p-values without gating on them
  (`aggregate.py`: "reported, not gating"). The multiple-testing screen rule (`tested_hypotheses_n > 1` requires
  `bh_adjusted`) and the stale/unknown `data_status` gate are `[OWNER]` synthetic additions, not E04 behaviour.
  Session-block confidence intervals are represented by the supplied integer-tick interval; this assignment audits
  its interpretation rather than resampling it.
- The synthetic input and output vocabulary, including `data_status`, are `[OWNER]` contract fields. The conclusion
  that an association establishes a causal result is a `[HYPOTHESIS]` under audit, not a claim about ES.

## Contract and precedence

The exact API, fields, strings, and integer interval encoding are in `task.json`. The seven screen failures are
reported in the fixed limitation order. Any of those failures produces `INSUFFICIENT_EVIDENCE`, even if the point
estimate and interval look positive. A `data_status` other than `FRESH` is a failed screen reporting
`STALE_OR_UNKNOWN_DATA`. With a passing screen, a non-positive estimate produces
`DOES_NOT_SUPPORT_CONCLUSION`; a zero-containing inclusive interval produces `COEXISTS_WITH_CONCLUSION`; an
observational positive result also produces `COEXISTS_WITH_CONCLUSION`; only a randomized positive result whose
interval excludes zero produces `SUPPORTS_CONCLUSION`. The limitation list is empty only when none of its listed
conditions applies. `interval_ticks` is always a two-element `[min, max]` integer list; no empty interval or
distribution is accepted.

## Boundaries

- `[EXCHANGE]` ES tick and cents facts are not used in the returned calculation; no price or money conversion is
  asserted.
- `[OWNER]` all payload fields including `data_status`, the 30-event and six-session gates, the 70% comparison,
  the multiple-testing gate, the integer-tick interval, the exact strings, and the precedence are synthetic
  interface rules.
- `[ESTABLISHED]` the event and session floors, 70% sign consistency, positive leave-one-session-out minimum,
  session-block uncertainty, and the frozen-definition gate are methodology requirements reflected in E03/E04.
  E04 reports Benjamini–Hochberg values without gating, so multiple-testing gating here is `[OWNER]`;
  observational-versus-randomized identification is not established by E03, E04, or BASELINE.md and is an
  `[OWNER]` interface distinction under this synthetic contract.
- `[HYPOTHESIS]` any claim that a particular order-flow pattern predicts or causes continuation is outside the
  scored interface. `[VENDOR]` behaviour, MDP tags, Rithmic, NinjaTrader and Flow42 detector truth are out of scope.

## Safety invariant and arithmetic

`failsafe_on_stale_or_unknown` means that incomplete, stale, unknown, or failed-screen evidence is reported as
`INSUFFICIENT_EVIDENCE`, never promoted to support by a positive point estimate. Stale and unknown inputs are
represented by `data_status` values `STALE` and `UNKNOWN`; both report `STALE_OR_UNKNOWN_DATA` and fail the screen.
The stale/unknown, failed-screen, boundary and interaction cases carry this invariant. All arithmetic is integer
arithmetic; no floats, files, network access, or real data are needed.
