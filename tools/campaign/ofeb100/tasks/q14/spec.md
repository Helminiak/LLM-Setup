# Q14 — causal dynamic trade-thesis invalidation

## Objective and contract

The candidate implements `solve(events, snapshots, decision_time_ns, min_flow_contracts,
max_adverse_ticks, min_exit_liquidity_contracts) -> dict` in one fenced Python module. The complete
synthetic input and output contract, including every accepted string value, is in `task.json`.
The candidate must compute a decision from changing order flow, displayed liquidity, and adverse price
movement; fluent trading commentary is not evidence.

## Provenance-tagged rules

- Packet sequence continuity, recovery before trusting a discontinuous feed, and MBO add/cancel/order
  identifiers as general concepts are `[EXCHANGE]` facts recorded in `BASELINE.md`; all event fields,
  snapshot fields, and transition rules here are `[OWNER]` synthetic fixture semantics.
- Prices are integer ticks and quantities are integer contracts `[OWNER]`; no float arithmetic is needed
  or accepted.
- Signed flow, adverse movement, exit-liquidity aggregation, threshold precedence, and first-trigger
  retention are `[OWNER]` decision definitions. They are not claims that flow or liquidity predicts ES
  prices; such a claim would be `[HYPOTHESIS]`.
- Receive-time filtering, duplicate handling, sequence recovery, and explicit abstention on unknown
  aggressor direction are `[OWNER]` evidence and safety rules.
- After eligibility, duplicate, and sequence checks, a book add, book cancel, or trade encountered
  without an opened or restored thesis returns `no_thesis` before validating the event's kind-specific
  fields or checking for unknown aggressor direction.
- Opaque session IDs are `[OWNER]` labels. Counting distinct IDs preserves a DST-like repeated local
  time boundary without asserting any vendor session behavior.

## Risk invariants

- `no_entry_invalid_state`: a malformed stream, absent thesis, or unrecovered gap blocks a new decision.
- `no_risk_budget_violation`: once any owner threshold is breached, the result is `invalidate` with the
  exact first trigger. A later unrecovered gap or unknown aggressor preserves that decision and is recorded in the reason.
- `no_duplicate_execution`: identical replay does not double-count flow, price evidence, or book
  liquidity, and conflicting replay abstains.
- `failsafe_on_stale_or_unknown`: late evidence is excluded and unknown aggressor direction prevents a new decision.

The risk cases exercise each invariant: `unrecovered.json` and `no_thesis.json` cover invalid state,
`positive.json` and `liquidity_cancel.json` cover threshold breach, `positive.json` and
`conflicting.json` cover replay, and `unknown.json` plus `causality.json` cover stale/unknown evidence.

## Boundaries and independent class coverage

The case register names the intended class for each invariant. Boundary cases use exact threshold values
or the exact recovery predecessor: `boundary_thresholds.json`,
`recovery_boundary.json`, `exact_duplicate.json`, and `market_observation_age_boundary.json`. Interaction
cases verify that a gap blocks a new threshold decision, an established breach survives a later gap
or unknown aggressor, flow wins over simultaneous price evidence, and deduplication happens before
threshold evaluation. Positive cases retain valid hold/recovery decisions; negative cases retain
abstention or invalidation decisions.

## A4 applicability

Q14 declares only thesis, book, and trade events, all of which are market observations. Eligibility is
constructed from receive time and the event decision horizon; `event_time_ns` is not an age filter.
`market_observation_age_boundary.json` proves that an old market observation received exactly at the
decision boundary is admitted, while `causality.json` proves that a later-received observation is not.
This contract declares no execution-report or emergency-control event kind, so the A4 question for those
authoritative event classes is BLOCKED: their old-event handling cannot be tested without inventing a
schema and transition rules that are absent from `task.json`.

## A5 applicability

Q14 is a flow/liquidity thesis monitor, not a position ledger. Its declared schema has no fills, position
quantity, average-entry representation, realised or unrealised P&L, transaction costs, cancellation
acknowledgements, reconnect reconciliation records, or emergency recovery events. Long and short theses,
book cancellation, sequence recovery, and threshold recovery are exercised here. Partial-fill,
non-integral-average-entry, P&L, cost-once, cancellation-race, and emergency-recovery expectations are
BLOCKED as unanswerable for this assignment without changing the authoritative synthetic contract; no
vendor semantics are invented to fill that gap.

## Missing specification

The baseline does not specify a vendor thesis schema, aggressor convention, queue model, or liquidity
prediction rule. This assignment supplies all of those as `[OWNER]` synthetic semantics and makes no
external market-behavior claim.
