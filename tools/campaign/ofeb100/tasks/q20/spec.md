# Q20 — Flow42/NinjaTrader closed-loop signal, execution, and risk control

## Objective and contract

The candidate implements the pure-stdlib controller described in `task.json`. It is a quantitative
integration ledger: it must reconcile authorized signals with execution reports, preserve partial fills,
enforce deterministic position and risk limits, and inhibit execution during an emergency state.

## Provenance-tagged rules

- Flow42 signal fields, NinjaTrader execution fields, lifecycle ordering, and snapshot fields are `[OWNER]`
  synthetic integration semantics. The baseline has no verified vendor artifact for these exact fields;
  the assignment makes no claim that they are actual platform wire schemas.
- Sequence continuity and recovery before trusting discontinuous evidence are `[EXCHANGE]` concepts in
  `BASELINE.md`; their use here is an explicit `[OWNER]` controller requirement.
- Integer ticks, contracts, and cents follow the representation requirements in `BASELINE.md`; the
  outright ES tick value is `[EXCHANGE]`. Weighted FIFO-free aggregate entry, realized P&L, commission,
  slippage, and residual-risk formulas are `[OWNER]` accounting definitions.
- Max position, risk budget, emergency inhibition, stale-data rejection, duplicate-fill rejection, and
  controlled resume are `[OWNER]` safety requirements. They are not claims about Flow42 or NinjaTrader.
- Opaque session IDs are `[OWNER]` labels; counting distinct values handles a repeated-local-time/DST-like
  boundary without inferring a vendor calendar.

## Risk invariants and missing specification

The risk cases name the invariants they exercise: unauthorized size cannot increase, risk budget cannot be
exceeded, execution replay cannot duplicate, a position cannot reverse without flattening, partial fills
must reconcile, position and target limits are deterministic, stale or unknown evidence fails safe, and an
emergency inhibition cannot be bypassed. The real platform order lifecycle, reconnect semantics, and broker
acknowledgement contract remain unspecified; only this synthetic contract is graded.
