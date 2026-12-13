# Q02 — sequence-gap detection, snapshot recovery, deterministic replay

## Objective and contract

The candidate implements `solve(events, snapshots, decision_time_ns) -> dict` in one fenced Python module. The
module reconstructs an order book from the owner-defined synthetic event contract in `task.json`.

The synthetic fields and transition meanings are `[OWNER]` fixture semantics, not claims about an exchange wire
format. MDP 3.0 packet sequence numbers and the need to recover a missed sequence before trusting the book are
`[EXCHANGE]` properties from the market-data portion of `BASELINE.md`; the exact JSON shape here is deliberately
owner-defined because the baseline does not specify a tag layout. A snapshot is authoritative through its stated
`snapshot_seq` `[OWNER]`.

## Provenance-tagged rules

- A receiver must not trust a book across a sequence discontinuity until it has recovery evidence `[EXCHANGE]`.
- Duplicate identity is determined by every event field except `recv_time_ns`: a retransmission with the same
  `seq` and all other fields equal is ignored after the first copy even when it arrived later; a same-sequence
  event differing in any other field is a conflicting duplicate and is unsafe `[OWNER]`.
- The decision horizon uses `recv_time_ns`; `event_time_ns` is descriptive and may not make a late-arriving event
  visible `[OWNER]`.
- Events are replayed in sequence order after the horizon filter, and a gap is recoverable only with a matching
  `snapshot_seq == next_eligible_seq - 1` `[OWNER]`.
- Explicit `session_id` values, including repeated local wall-clock times around DST, are authoritative `[OWNER]`.
  The fixture does not provide enough information to derive exchange session boundaries from wall-clock text, so
  such inference is not graded `[OWNER]`.
- Prices are integer ticks and quantities are integer contracts `[OWNER]`; no floating-point arithmetic is needed.

## Timing and fixtures

Every event contains `event_time_ns`, `recv_time_ns`, and `decision_time_ns`. The call argument
`decision_time_ns` is the horizon. A candidate using an event whose receive time is after that horizon is using
lookahead, even if its event time is earlier. Fixtures include out-of-order input, duplicate replay, a missing
sequence with matching snapshot recovery, an unrecovered gap, and a repeated local-time/DST boundary represented by
explicit session IDs.

## Risk and budget

This is not one of the risk-critical assignments. `max_tokens` is 8192 and the grader timeout is 300 seconds. The
grader requires exact integer book aggregation and deterministic status/reason fields; prose outside the artifact is
not an API response.

## Missing specification

The baseline does not specify a vendor snapshot message, replay protocol, or session-calendar algorithm. This task
therefore grades only the stated owner fixture contract and does not assert that it is Rithmic, CME, NinjaTrader, or
any other vendor's wire behaviour.

## Bootstrap and equal-sequence snapshots

The first eligible event bootstraps the replay: its sequence becomes the
expected sequence, so no initial prefix or snapshot is required and there is
no gap before it. Multiple supplied snapshots with the same `snapshot_seq`
are identical by construction; no precedence rule is needed and treating an
identical copy as the same snapshot is correct.
