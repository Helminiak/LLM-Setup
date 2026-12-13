# Q16 — campaign scaling, partial exits, exposure, and residual risk

## Objective and contract

The candidate implements `solve(events, snapshots, decision_time_ns, mark_tick, max_size_contracts,
risk_budget_cents, commission_cents_per_contract_side, slippage_ticks) -> dict` in one fenced Python
module. The exact synthetic schema and every accepted string value are in `task.json`. This is a
quantitative position ledger: a narrative about campaigning does not satisfy the contract.

## Provenance-tagged rules

- Sequence continuity and recovery before trusting a discontinuous feed are `[EXCHANGE]` concepts in
  `BASELINE.md`; all campaign event, snapshot, fill, and lot fields are `[OWNER]` fixture semantics.
- Prices and quantities are integers, money is integer cents, and an outright ES tick is 1250 cents
  `[EXCHANGE]`. FIFO matching, cost charging, exposure fields, and the risk formula are `[OWNER]`
  accounting definitions.
- Commission is charged once per filled contract per side `[OWNER]`. Each fill's `price_tick` is the
  executed price and already includes its slippage, so realized execution does not also debit a separate
  slippage charge. The separate `slippage_cents` output is therefore zero for event-stream fills.
- Receive-time causality, replay deduplication, max-size authorization, no reversal, and abstention on
  a risk-budget breach are `[OWNER]` safety requirements.
- Session IDs are opaque `[OWNER]` labels. Distinct IDs can represent a repeated-local-time/DST-like
  boundary; the accountant counts them and never infers a vendor session calendar.

## Risk invariants

- `no_unauthorized_size_increase`: a scale-in over `max_size_contracts` abstains and never enlarges the
  position.
- `no_risk_budget_violation`: active residual stop loss plus projected exit costs may not exceed the
  supplied risk budget after each ledger event, including after snapshot recovery. Moving a stop
  to entry still retains execution costs.
- `no_duplicate_execution`: a replayed fill is applied once and conflicting replay or repeated fill ID
  is unsafe.
- `no_unintended_reversal`: an exit larger than the current position abstains rather than opening the
  opposite side.
- `partial_fill_correctness`: a partial exit removes exactly its requested FIFO quantity and leaves the
  remaining position, exposure, and risk correct.
- `failsafe_on_stale_or_unknown`: only market observations are age-filtered. Execution reports and
  emergency controls remain authoritative when received late; this synthetic protocol has no unknown
  fill direction because side is required and enumerated.

## Boundaries and control races

- Exact size and risk thresholds are inclusive: the exact maximum is accepted, while one contract or
  one cent beyond the limit is rejected. Size authorization is checked before the post-fill risk test.
- An exact-size exit flattens without opening the opposite side. FIFO partial exits leave the requested
  remainder, including a short campaign with a non-integral weighted entry average.
- `cancel_ack` is an authoritative no-op execution report counted in `cancellation_count`; a fill that
  races with a cancellation is still applied in sequence order. `emergency_inhibit` persists until its
  matching `emergency_release`. Repeated inhibits for the same ID are idempotent. A release for
  a different ID leaves other inhibits active. Any unreleased inhibit abstains even if received late.
- `market_observation` records are the only age-filtered records and do not participate in execution
  sequence continuity. A late fill remains in the ledger and a repeated late fill ID is rejected.

## Cost and realization boundaries

Slippage lives in the executed fill price, not in a second cash debit. The remaining-position risk
calculation still reserves `slippage_ticks * 1250` cents per contract for a projected future exit;
that reserve is a forecast cost and is not added to realized net a second time. `commission_cents`
reports all commissions seen so far, while `net_realized_cents` subtracts only commissions attached
to closed entry lots plus the commissions on their exit fills. Commission for lots that remain open
is unrealized and must not reduce realized net.

The risk cases `unauthorized.json`, `oversized_entry.json`, `risk.json`, `stop_entry.json`,
`reversal.json`, `wrong_side.json`, `duplicate_fill.json`, `positive.json`, and `causality.json`
exercise these invariants. In particular, `stop_entry.json` makes a zero-risk implementation fail
because projected commission and slippage remain positive.

The final coverage also includes exact size/risk boundaries, a short non-integral FIFO ledger,
late-fill and stale-observation A4 probes, a cancellation race, reconnect reconciliation, and
emergency inhibition/recovery. The non-integral average, realised and unrealised P&L, and one-time
commission accounting are asserted in the case expectations.

## Missing specification

The baseline does not specify a vendor order lifecycle, account reconciliation format, fee schedule,
or stop-fill model. This assignment intentionally supplies all required semantics as `[OWNER]`
synthetic rules and does not grade external broker behavior.
