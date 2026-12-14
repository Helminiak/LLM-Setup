# q28 — reconnect reconciliation with stale observations and in-flight orders

## Objective

The candidate reconstructs an open position after a disconnect. A venue snapshot is authoritative about whether an
in-flight order is still working; `UNKNOWN` is fail-safe and never becomes working merely because local state said it
was working. A fill report that arrives after reconnect remains authoritative, while a late acknowledgement with the
same execution ID cannot create another fill.

This assignment is distinct from q27: q27 resolves a single cancel/replace race and chain target; q28 resolves
post-reconnect authority, unknown-order handling, duplicate acknowledgements, and age filtering by record kind.

## Provenance

- E10 is the local bridge evidence for reconnect, sequence failure, clearing state, and fresh-epoch recovery. The
  production mapping remains partial, so this suite uses an explicit `[OWNER]` event contract rather than claiming
  a broker wire guarantee.
- E08 measures aggressor ID and passive order ID presence and `execution_start/end` grouping in the captured data.
  It does not establish execution-ID deduplication, nor that every venue report has the same field or delivery
  ordering; duplicate-execution protection is an `[OWNER]` policy rule.
- E01/E02 register rows are a component comparison matrix and an engine-feature summary. They do not establish
  integer tick-grid processing or integer-cent arithmetic; the integer tick rule is `[OWNER]`/`[EXCHANGE]` from
  `BASELINE.md`, not an E01/E02 capability. E01/E02 are reused only for the event-model shape, not for order lifecycle.
- The 1250-cent ES outright tick value is `[EXCHANGE]` from `BASELINE.md`.
- The evidence register defines rows for Q01–Q20 only; Q28 has no register row. Reuse and gap are stated inline here.

## Boundaries

- `[EXCHANGE]` an outright ES tick is 1250 cents per contract; prices, quantities, and money remain integers.
- `[VENDOR]` E10's reconnect and clearing evidence and E08's execution-ID measurement are reused only for the
  problem shape. The synthetic record names and state transitions are not asserted as Rithmic wire semantics.
- `[OWNER]` record-kind classification, timestamp rule, venue snapshot authority, UNKNOWN fail-safe policy,
  emergency persistence, output vocabulary, and receive-order processing are the scored contract.
- `[EMPIRICAL]` no new measurement is made; all fixtures are deterministic synthetic records.
- `[HYPOTHESIS]` none is graded. A late report is supplied as an authoritative event by the fixture contract.

## A4, precedence, and arithmetic

Record kind is classified before age. Only `market` can be stale. Execution and emergency records are never dropped
for age, and an emergency `INHIBIT` remains until `RELEASE`; a fresh market record cannot override it. Duplicate
`exec_id` is ignored before all accounting. Venue snapshots set order authority; UNKNOWN always has zero working
quantity and makes `safe_to_trade` false. A later execution may change position even for an UNKNOWN order, but cannot
make that order working. A venue snapshot introduces an order entry even when its ID was absent from `local_orders`;
when a unique execution reduces a WORKING order's remaining working quantity to zero, that order's state becomes FILLED.

`order_states` is encoded as an ascending list of dictionaries. `avg_entry_ticks` is a reduced integer rational pair;
flat is `[0,1]`. Same-side fills average the old rational average with the fill price without dropping the old
denominator: from `[n,d]` with open size `p` and a same-side fill `q` at price `x`, the new average is
`[n*|p| + x*|q|*d, (|p|+|q|)*d]` reduced. There are no interval or distribution fields, so no empty-set encoding
applies. All accepted strings are enumerated in `task.json`: order states `WORKING`, `UNKNOWN`, `CANCELLED`, `FILLED`;
emergency states `CLEAR`, `INHIBITED`; and actions/record kinds as listed there.

All inputs are integral: prices, quantities, timestamps, and fee rates are integers, and every average is an exact
rational pair. Realised P&L is accumulated as an exact rational across all closes and unrealised P&L is computed as an
exact rational; the two reported cent values must each be integral. The grader asserts that both reported exact cent
values have denominator one; a non-integral reported result is rejected rather than rounded (no floor or truncation is
applied at intermediate closes or at output), so fixtures are chosen to keep every reported cent result integral while
allowing fractional intermediate closes that sum to an integral realised total.

Fixtures cover an UNKNOWN order, stale market plus stale execution, duplicate fill acknowledgement, duplicate execution
exec_id, exact market-age boundary, a working-order boundary and snapshot-introduced zero-working FILLED transition,
long and short positions, a non-integral average, a fractional intermediate average followed by another same-side fill,
fractional closes summing to an integral realised total, realised and unrealised P&L, one-time fees, and emergency
inhibition followed by controlled recovery.

