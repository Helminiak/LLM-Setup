# Q08 — aggressor classification, unknown direction, and classification bias

## Objective and contract

The candidate implements `solve(events, snapshots, decision_time_ns) -> dict` in one fenced Python module.
The complete synthetic quote, trade, replay, and output contract is stated in `task.json`.

The event names and fields are `[OWNER]` fixture semantics, not a claim that a particular exchange or vendor
publishes this JSON. The task tests causal classification from the evidence supplied and requires abstention
when direction is not observable. It does not claim that an aggressor label predicts returns `[HYPOTHESIS]`.

## Provenance-tagged rules

- MDP 3.0 sequence numbers and recovery before trusting a discontinuous book are `[EXCHANGE]` properties
  recorded in `BASELINE.md`; the snapshot JSON and replay details here are `[OWNER]`.
- A trade exactly at a strictly separated ask is buy aggression and exactly at a strictly separated bid is
  sell aggression `[OWNER]`.
- A trade inside or outside the current quote, a trade at a locked bid/ask touch, and a trade without a
  causal quote have unknown direction `[OWNER]`. The classifier must not invent a side for these cases.
- The signed imbalance uses only known buy and sell quantities `[OWNER]`. The reported bias range adds or
  subtracts all unknown quantity, quantifying the sensitivity that would result from forcing unknown trades
  to a side `[OWNER]`; it is not a market statistic or a claim about true aggressor labels.
- `status` reports replay/validation outcome and `label` reports classification outcome. `status` is `abstain`
  only for `no_data`, `invalid_transition`, `conflicting_duplicate`, or `unrecovered_gap`; after a successful
  replay it is `recovered` if snapshot recovery was used, otherwise `complete`, regardless of `label`.
- The complete reason vocabulary is `no_data`, `invalid_transition`, `conflicting_duplicate`,
  `unrecovered_gap`, `no_trades`, `unknown_aggressor_direction`, and `complete_classification`. For successful
  replay, reason precedence is no trades, unknown direction, then complete classification; the corresponding
  labels are `abstain`, `abstain`, and `classified`.
- Supplied thresholds and integer ppm arithmetic are task parameters `[OWNER]`; no floating-point price or
  money arithmetic is needed.

## Timing, recovery, and fixtures

Only `recv_time_ns <=` the call horizon and event `decision_time_ns <=` that horizon are observable `[OWNER]`.
`event_time_ns` is descriptive and cannot admit a later-received quote or trade. Eligible events are
deduplicated and replayed by sequence. Fixtures include out-of-order input, an identical duplicate, a
conflicting duplicate, an unrecovered gap, matching snapshot recovery, a repeated-local-time/DST session
boundary, unknown direction at an inside and locked price, and a late receive-time causality probe.

All prices and quantities are integers `[OWNER]`; `unknown_share_ppm` uses floor integer division exactly as
specified in the prompt. The range endpoints are integer quantities. A candidate that assigns unknown
volume to buy or sell has a measurable classification bias and fails the audit cases.

## Missing specification

The baseline does not specify a vendor aggressor tag, quote/trade timestamp ordering convention, or wire
snapshot format. This assignment intentionally supplies its own synthetic ordering and abstention contract;
it does not guess at CME or vendor behaviour.
