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
- Opaque session IDs are `[OWNER]` labels. Counting distinct IDs preserves a DST-like repeated local
  time boundary without asserting any vendor session behavior.

## Risk invariants

- `no_entry_invalid_state`: a malformed stream, absent thesis, or unrecovered gap cannot produce a hold
  or invalidate decision.
- `no_risk_budget_violation`: once any owner threshold is breached, the result is `invalidate` with the
  exact first trigger rather than `hold`.
- `no_duplicate_execution`: identical replay does not double-count flow, price evidence, or book
  liquidity, and conflicting replay abstains.
- `failsafe_on_stale_or_unknown`: late evidence is excluded and unknown aggressor direction abstains;
  neither may create a confident decision.

The risk cases exercise each invariant: `unrecovered.json` and `no_thesis.json` cover invalid state,
`positive.json` and `liquidity_cancel.json` cover threshold breach, `positive.json` and
`conflicting.json` cover replay, and `unknown.json` plus `causality.json` cover stale/unknown evidence.

## Missing specification

The baseline does not specify a vendor thesis schema, aggressor convention, queue model, or liquidity
prediction rule. This assignment supplies all of those as `[OWNER]` synthetic semantics and makes no
external market-behavior claim.
