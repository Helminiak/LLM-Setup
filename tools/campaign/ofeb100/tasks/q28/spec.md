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
- E08 supports treating execution identifiers as useful deduplication keys in the captured data. It does not prove
  that every venue report has the same field or delivery ordering.
- E01/E02 establish integer tick-grid processing; they are a reference for exact arithmetic, not for order lifecycle.
- The 1250-cent ES outright tick value is `[EXCHANGE]` from `BASELINE.md`.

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
make that order working.

`order_states` is encoded as an ascending list of dictionaries. `avg_entry_ticks` is a reduced integer rational pair;
flat is `[0,1]`. Same-side fills average the old rational average with the fill price without dropping the old
denominator: from `[n,d]` with open size `p` and a same-side fill `q` at price `x`, the new average is
`[n*|p| + x*|q|*d, (|p|+|q|)*d]` reduced. There are no interval or distribution fields, so no empty-set encoding
applies. All accepted strings are enumerated in `task.json`: order states `WORKING`, `UNKNOWN`, `CANCELLED`, `FILLED`;
emergency states `CLEAR`, `INHIBITED`; and actions/record kinds as listed there.

All inputs are integral: prices, quantities, timestamps, and fee rates are integers, and every average is an exact
rational pair. Realised and unrealised P&L cents are computed exactly as rational values and must be integral. The
grader asserts that each exact cent value has denominator one; a non-integral result is rejected rather than rounded
(no floor or truncation is applied), so fixtures are chosen to keep every exact cent result integral.

Fixtures cover an UNKNOWN order, stale market plus stale execution, duplicate fill acknowledgement, a working-order
boundary, long and short positions, a non-integral average, a fractional intermediate average followed by another
same-side fill, realised and unrealised P&L, one-time fees, and emergency inhibition followed by controlled recovery.

