# Q04 — absorption versus exhaustion under conflicting evidence

## Objective and contract

The candidate implements `assess(events, target_side, target_price_tick, decision_time_ns,
min_aggressive_qty, min_replenishment_qty) -> dict` in one fenced Python module. The output is a compact,
quantitative classification over the synthetic evidence contract stated in `task.json`.

The event names and fields are `[OWNER]` fixture semantics. The baseline permits hypotheses about whether
absorption, exhaustion, sweeps, or icebergs predict continuation, but does not establish such a market law
`[HYPOTHESIS]`; therefore this task grades reconstruction of supplied evidence and explicit uncertainty only.

## Provenance

- Builds on E01 (VolDynamics, PARTIAL) and E05 (Flow42 theory of operation). E05 documents the component
  pipeline and epistemic status but does not establish an absorption-versus-exhaustion distinction; it is cited
  as context, not as the source of the classification rule.
- Register row Q04 directs reuse of E01's exhaustion definition, specifically “after at least one ATR of run”.
  The synthetic contract has no ATR, run-length, or volatility input, so this assignment does **not** implement
  that condition and does not claim a narrower version of it. E01's ATR-run condition remains a behavioural
  reference only, not mathematical ground truth.
- Exhaustion here is a separate, explicitly `[OWNER]`-defined proxy over the available fields: observed
  target-level consumption (`final_displayed_qty == 0`) followed by known target-direction continuation. It is
  not derived from E01 or E05 and must not be credited to them.
- The assignment adds causal receive-time filtering, integer replenishment arithmetic, strict input validation,
  and explicit abstention for unknown or conflicting evidence; those are `[OWNER]` additions, not Flow42 claims.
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
`decision_time_ns`; only events with `recv_time_ns <= decision_time_ns` and event `decision_time_ns <=` that
horizon are observable. Using an earlier event time to include a later receive is lookahead. Eligible evidence
is sorted by `(event_time_ns, recv_time_ns, input order)` before metrics are computed. Metrics use integer ticks
and integer contracts; no float price or quantity arithmetic is permitted. Fixtures include out-of-order input
(the `out_of_order_sorted` fixture lists events in reverse event-time order), clear positive cases for both
sides, a negative unknown-direction case, a genuinely ambiguous conflict, a causal receive-time probe, an
event-decision-time probe, a later-book override, and malformed-input rejection cases.

## Rule disambiguation (single implementable reading)

The written rule in `task.json` is the contract. This section records the exact readings that remove the
previously ambiguous passages:

- **Target trade.** A trade event with `side == target_side` and `price_tick == target_price_tick`. Its
  replenishment contribution is computed for **every** target trade regardless of aggressor (buy, sell, or
  unknown). Only trades whose aggressor equals the target direction contribute to `aggressive_qty`; only
  aggressor `unknown` contributes to `unknown_qty` and triggers the unknown-direction abstention. Continuation
  trades are same-side trades at `target_price_tick + 1` (A) or `target_price_tick - 1` (B) with the target-direction
  aggressor.
- **final_displayed_qty.** Scan eligible evidence in sorted order; a target book event sets it to `displayed_qty`
  and a target trade sets it to `displayed_after`. The value is therefore the last target book's `displayed_qty`
  if that book is later than every target trade, otherwise the last target trade's `displayed_after`. If no
  eligible target book or target trade exists, it is 0.
- **Absorption evidence.** `aggressive_qty >= min_aggressive_qty` and
  `replenished_qty >= min_replenishment_qty` and `final_displayed_qty > 0`.
- **Continuation evidence.** `continuation_qty > 0`.
- **Conflict and precedence.** The conflict abstention is evaluated first: if absorption evidence and
  continuation evidence both exist, the result is `abstain` / `conflicting_absorption_and_exhaustion_evidence`,
  even when an unknown-aggressor trade is also present. Only otherwise are the fallback reasons considered, in
  this exact order: `unknown_aggressor_direction` (any eligible target trade has aggressor `unknown`),
  `insufficient_aggressive_volume` (`aggressive_qty < min_aggressive_qty`), then classification as `absorption`
  or `exhaustion`, then `insufficient_evidence`.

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

Inputs are well-formed only when `target_side` is exactly `A` or `B`, every event is an object with `kind`
exactly `book` or `trade` and `side` exactly `A` or `B`, all required fields for the event kind are present
(book: `kind`, `side`, `price_tick`, `displayed_qty`, `event_time_ns`, `recv_time_ns`, `decision_time_ns`;
trade: `kind`, `side`, `price_tick`, `qty`, `aggressor`, `displayed_before`, `displayed_after`,
`event_time_ns`, `recv_time_ns`, `decision_time_ns`), all prices, quantities, thresholds, and timestamps are
integers (booleans and floats are rejected), quantities (`qty`, `displayed_qty`, `displayed_before`,
`displayed_after`) and thresholds (`min_aggressive_qty`, `min_replenishment_qty`) are non-negative, and
`aggressor` is exactly `buy`, `sell`, or `unknown`. Any malformed argument or event must be rejected by raising
`ValueError` before returning a result.
