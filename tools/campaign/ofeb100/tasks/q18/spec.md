# Q18 — causal event-driven execution simulation

## Objective and contract

The candidate implements the pure-stdlib `solve` module described in `task.json`. It must model
activation latency, displayed queue ahead, FIFO working orders, partial fills, cancellation, integer
cash accounting, and marked net expectancy. Narrative execution commentary is not evidence.

## Provenance-tagged rules

- Packet sequence continuity and recovery before trusting a discontinuous feed are `[EXCHANGE]` concepts
  recorded in `BASELINE.md`; all event fields, snapshots, and queue semantics here are `[OWNER]` synthetic
  fixture semantics.
- Integer ticks, contracts, and cents are `[OWNER]` representation requirements consistent with the
  `[EXCHANGE]` ES tick value in `BASELINE.md`; no floating-point price or money arithmetic is accepted.
- Activation latency, displayed quantity ahead, FIFO ordering, touch-not-fill behavior, and cancellation
  timing are `[OWNER]` assumptions. They are not claims about CME, Rithmic, or NinjaTrader behavior.
- Commission, slippage, mark valuation, and floor expectancy are `[OWNER]` accounting definitions.
- Cancellation arbitration is `[OWNER]`: a cancel removes only the named order's unfilled remainder and never
  reverses already-filled contracts or their accounting. A fill is committed when its trade is processed, so
  eligibility established before cancellation takes effect still counts. For a cancel and trade at the same
  `event_time_ns`, ascending `seq` is the tie-break: the lower-sequence event is processed first, and due
  cancellation is applied before the cancel event itself. Queue-ahead is consumed before working orders; a
  cancel while that queue is draining leaves prior queue-wait counts unchanged, removes the remaining order,
  and cannot promote or refill it.
- Receive-time filtering and sequence recovery are `[OWNER]` evidence rules; opaque session IDs are
  `[OWNER]` labels, so repeated IDs can represent a DST-like boundary without a vendor calendar claim.

## Causality and missing specification

Only evidence received by the decision horizon and explicitly decision-authorized by that horizon may
affect the result. The baseline does not specify a vendor queue model or order-event wire contract. This
assignment supplies a complete synthetic model and does not grade external venue behavior.

## Risk and quality notes

The grader checks that a quote touch alone cannot fill, latency delays eligibility, queue priority is FIFO,
partial fills leave outstanding quantity, and commission/slippage are charged once. Fixtures include
missing sequence recovery, duplicate and late events, out-of-order input, cancellation, and repeated
opaque sessions.
