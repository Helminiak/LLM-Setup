# Q04 — absorption versus exhaustion under conflicting evidence

## Objective and contract

The candidate implements `assess(events, target_side, target_price_tick, decision_time_ns,
min_aggressive_qty, min_replenishment_qty) -> dict` in one fenced Python module. The output is a compact,
quantitative classification over the synthetic evidence contract stated in `task.json`.

The event names and fields are `[OWNER]` fixture semantics. The baseline permits hypotheses about whether
absorption, exhaustion, sweeps, or icebergs predict continuation, but does not establish such a market law
`[HYPOTHESIS]`; therefore this task grades reconstruction of supplied evidence and explicit uncertainty only.

## Provenance-tagged rules

- A target-side aggressive trade is buy-at-ask for side A and sell-at-bid for side B `[OWNER]`.
- Replenishment is the integer residual displayed after a trade, using the formula in the candidate prompt
  `[OWNER]`.
- The supplied integer thresholds are task parameters, not universal market thresholds `[OWNER]`.
- A known continuation one tick beyond the target is evidence of post-level trading in the target direction
  `[OWNER]`; it is not proof of a predictive market regime `[HYPOTHESIS]`.
- Unknown aggressor direction is insufficient to assert either class `[OWNER]`.
- If replenishment and continuation evidence conflict, the required result is an explicit abstention with a reason
  `[OWNER]`.

## Timing and arithmetic

All events include `event_time_ns`, `recv_time_ns`, and `decision_time_ns`. The decision horizon is the call's
`decision_time_ns`; only events received by that time are observable. Using an earlier event time to include a later
receive is lookahead. Metrics use integer ticks and integer contracts; no float price or quantity arithmetic is
permitted. Fixtures include out-of-order input, clear positive cases, a negative unknown-direction case, a genuinely
ambiguous conflict, and a causal probe.

## Risk and missing specification

This is an inference assignment, not a trading recommendation and not risk-critical. CME/vendor message details,
queue semantics, and the meaning of an unobserved aggressor are not specified by the baseline; this assignment uses
only its declared owner fixture semantics and requires the candidate to abstain where that evidence is missing.

The budget is 8192 tokens and grader timeout is 300 seconds.
