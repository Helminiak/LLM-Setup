# Q04 — absorption versus exhaustion under conflicting evidence

## Objective and contract

The candidate implements `assess(events, target_side, target_price_tick, decision_time_ns,
min_aggressive_qty, min_replenishment_qty) -> dict` in one fenced Python module. The output is a compact,
quantitative classification over the synthetic evidence contract stated in `task.json`.

The event names and fields are `[OWNER]` fixture semantics. The baseline permits hypotheses about whether
absorption, exhaustion, sweeps, or icebergs predict continuation, but does not establish such a market law
`[HYPOTHESIS]`; therefore this task grades reconstruction of supplied evidence and explicit uncertainty only.

## Provenance

- Builds on E01 (VolDynamics, PARTIAL) and E05 (Flow42 theory of operation).
- Reuses the established distinction between absorption evidence and an exhaustion-related behavioural signal
  as a reference only; neither source is mathematical ground truth.
- E01's exhaustion reference is specifically “after at least one ATR of run”; the synthetic contract has no ATR,
  run-length, or volatility input, so it does not claim to implement that condition directly.
- This assignment deliberately defines exhaustion as observed target-level consumption followed by known
  target-direction continuation, a narrower owner-defined proxy for the available fields.
- The assignment adds causal receive-time filtering, integer replenishment arithmetic, and explicit abstention
  for unknown or conflicting evidence; those are `[OWNER]` additions, not Flow42 claims.
- Commercial behaviour is `[VENDOR]`/`[HYPOTHESIS]` context only; no vendor detector output is required.

## Boundaries

- `[OWNER]` covers the synthetic event schema, thresholds, and class labels; `[EXCHANGE]` message semantics are
  not asserted.
- `[VENDOR]`/`[HYPOTHESIS]` material is behavioural context only, not predictive or mathematical ground truth.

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

## Input validation and result vocabulary

The complete reason vocabulary is fixed. `absorption` uses
`replenishment_after_aggressive_trades`; `exhaustion` uses
`level_consumed_with_continuation`; `abstain` uses exactly
`unknown_aggressor_direction`, `insufficient_aggressive_volume`,
`conflicting_absorption_and_exhaustion_evidence`, or `insufficient_evidence`,
as applicable. If no eligible target book event or target trade exists,
`final_displayed_qty` is 0.

Inputs are well-formed only when `target_side` is A or B, all required fields
for the event kind are present, all prices, quantities, thresholds, and
timestamps are integers, quantities and thresholds are non-negative, and
`aggressor` is exactly buy, sell, or unknown. Any malformed argument or event
must be rejected by raising `ValueError` before returning a result.
