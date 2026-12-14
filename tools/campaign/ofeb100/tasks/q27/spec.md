# q27 — cancel/replace race after a partial fill

## Objective

The candidate reconciles one order chain when a partial fill lands after a replacement request but before its
acknowledgement. The requested replacement quantity is a chain-level target, so the race fill consumes that target;
using the acknowledgement's stale venue quantity would resurrect contracts. The result also reconciles the signed
position and exact P&L without counting an execution acknowledgement as another fill.

## Provenance

- [OWNER] No evidence-register Q-row exists for Q27: the register's assignment table (`EVIDENCE-REGISTER.md`
  section 2) has rows for Q01–Q20 only; no row is invented for Q27 and reuse and gap are stated inline here.
- E08 records that 73 % of TRADE records carry aggressor and passive order IDs and that `execution_start/end` groups
  aggressor orders. It documents order IDs and execution grouping, not unique execution IDs; the stable synthetic
  `exec_id` deduplication rule is an `[OWNER]` interface rule. E08 does not establish a broker wire contract.
- E10 is the verified local Rithmic/NT8 bridge evidence for lifecycle and reconnect work, but its production wire
  mapping is not assumed here. The event schema and cancel/replace semantics are an `[OWNER]` synthetic contract.
- E01/E02 establish integer tick-grid processing in the local order-flow engine; the event stream here is a small,
  deterministic execution-only fixture, not a claim about Flow42 behaviour.
- The ES outright tick value of 1250 cents is `[EXCHANGE]` from `BASELINE.md`; all quantities and prices are integers.

## Boundaries

- `[EXCHANGE]` one outright ES tick is 1250 cents per contract; no calendar-spread arithmetic is used.
- `[VENDOR]` E08/E10 are evidence that execution identifiers and lifecycle/reconnect concerns exist in our systems;
  they do not prove the synthetic field names or venue acknowledgement timing.
- `[OWNER]` event kinds, chain target semantics, listed receive-order causality, output vocabulary, stale
  `venue_remaining_qty`, and P&L encoding are the scored interface.
- `[EMPIRICAL]` no new measurement is made; fixtures contain no live or licensed data.
- `[HYPOTHESIS]` none is graded. A fill-after-request is a supplied scenario, not a universal venue guarantee.

## Contract, precedence, and arithmetic

Events are consumed in listed `recv_time_ns` order. A fill is applied regardless of whether a request or
acknowledgement has already appeared. Duplicate `exec_id` is ignored before any quantity, position, fee, or P&L
change. The replacement target is authoritative over the acknowledgement's informational remaining quantity. An
old-order cancel acknowledgement cannot cancel the active replacement. Status precedence is: a filled target is
`FILLED`; otherwise an active cancellation is `CANCELLED`; otherwise positive working quantity is `WORKING`.

`avg_entry_ticks` is a reduced integer rational `[numerator, denominator]`, with `[0,1]` for a flat position.
`realized_pnl_cents`, `unrealized_pnl_cents`, and `fees_cents` are integer cents. No interval or distribution output
exists, so there is no empty-set encoding to interpret.

The cases include long and short chains, partial fills, a fill exactly at the replacement boundary with a duplicate
execution report, an old-order cancel leaving a positive WORKING remainder, an active cancellation at a filled target,
duplicate execution reports, non-integral average entry retained after a partial close, realised and unrealised P&L,
and one-time fees.

