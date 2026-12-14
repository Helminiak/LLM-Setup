# q19 — Rithmic integration boundary and order lifecycle reconciliation

[OWNER] Implement `reconcile(data)` in Python. Your entire answer must be one ```python fenced block containing the module defining that function. Return a plain dictionary using strings, integers and null (`None`). The grader passes a decoded fixture to the function. Use Python built-ins or public computation helpers from `bisect`, `collections`, `copy`, `math`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator` and `typing`. Use exact integer arithmetic with no file access, network, processes, environment access or interpreter introspection. The decision recommends at most one send. The exercise does not transmit orders.

[OWNER] The fixture is a normalized synthetic lifecycle journal at an adapter boundary. Its record names, sequence and epoch meanings, snapshot atomicity and replay identity are exercise requirements. The actual Rithmic wire/API mapping, fill identity and replay behavior across reconnects, cancel/replace races, and snapshot synchronization guarantees require verified bridge evidence before using this policy in production. They are outside the scored synthetic interface. The base journal is quantity-only. The optional accounting and control extensions below are also synthetic.

## Decision, connection and known sequence

[OWNER] Input has `decision_time_ns`, `session_open_ns`, `session_close_ns`, `max_age_ns` (nonnegative), `max_position_qty` (nonnegative), `local_position_qty` (signed local estimate), `sent_intent_ids` (durable local IDs), `connections`, `watermark`, `events`, and `intent: {id, mode, side, qty}`. All IDs are integers. Buy side is +1 and sell side is -1. Intent qty is a positive integer. `mode` is exactly `entry` (adds exposure) or `reduce` (reduces an existing position). The session bounds are supplied UTC nanoseconds, open inclusive and close exclusive. Reconstruct across the session boundary because an outstanding order can carry through it. The session gate applies to both intent modes.

[OWNER] All timestamps are absolute UTC nanoseconds. A connection record is `{epoch, kind, event_time_ns, recv_time_ns}`, with a nonnegative integer epoch and `kind` exactly `connect` or `disconnect`. A record is visible when both timestamps are at or before the decision. For each epoch there is at most one distinct connect and one distinct disconnect, with duplicates differing at most in receipt time. The disconnect source time is at or after the connect's. Choose the greatest visible epoch. The connection is usable if that epoch has a visible connect and no visible disconnect. A disconnect in an older epoch has no effect on the current epoch. A visible disconnect wins within the same epoch, including source-time ties.

[OWNER] All journal records and the separate `watermark` use `{epoch, seq, event_time_ns, recv_time_ns}`. The watermark is that object or null. Each snapshot and delta additionally has a `kind` and the payload below. For journal records and watermark, use only visible records in the current epoch whose source time is at or after the current connection's connect source time. Receipt time is at or after source time for all records. Array order is arbitrary. A usable watermark advertises the sequence through which the adapter has observed activity and doubles as a heartbeat. Its freshness comes from source time. Age exactly `max_age_ns` is fresh.

[OWNER] Start from a visible `snapshot` at the greatest sequence. It is authoritative through that sequence, inclusive, and carries the entire position, outstanding order list and deduplication sets. Among permitted copies of the chosen snapshot or any delta above that snapshot, copies with the same sequence must agree on all fields, including list order, except receipt time. Conflicting copies invalidate state. Discard lower snapshots and deltas at or below the chosen snapshot, even if received later. The target sequence is the maximum of snapshot sequence, greatest eligible delta sequence (if any), and usable watermark sequence (if any). Every sequence above the snapshot through the target needs a visible delta. Replay those deltas once in ascending sequence. A new snapshot can cover a gap. A retransmission can also repair a gap, including if received exactly at the decision. A new watermark alone cannot repair a gap.

## Snapshot and deltas

[OWNER] The snapshot payload is `{position_qty, orders, used_intent_ids, executions}`. `position_qty` is signed. Each outstanding order has `{order_id, intent_id, side, leaves_qty, phase}` with unique order and intent IDs and positive leaves. The exact `phase` strings are `pending_ack`, `working` and `pending_cancel`. `used_intent_ids` is the set represented as a list of all accepted submit intent IDs through the snapshot, including IDs of active, filled, rejected and cancelled orders. `executions` is the set represented as a list of `{exec_id, order_id, qty}` with unique execution IDs for all executions already included in the snapshot position. These IDs are stable across epochs in the fixture.

[OWNER] The delta `kind` and complete payload are below. The list below and `snapshot` exhaust the journal `kind` vocabulary. Quantities in payloads are positive. During replay an invalid transition makes state unknown.

| Journal `kind` | Payload | Valid transition |
|---|---|---|
| `submit` | `order_id, intent_id, side, qty` | Order ID is absent from outstanding orders and intent ID is unused in snapshot/replayed submissions. Record intent as used and reserve qty as `pending_ack`. |
| `ack` | `order_id` | `pending_ack` becomes `working` with the same leaves. |
| `reject` | `order_id` | Remove an order in `pending_ack`. Its intent stays used. |
| `cancel_request` | `order_id` | `working` becomes `pending_cancel` with the same leaves. |
| `cancel_ack` | `order_id` | Remove a `pending_cancel` order and release its remaining leaves. |
| `reduce_ack` | `order_id, leaves_qty` | A `working` order's leaves become the supplied strictly smaller positive quantity. |
| `fill` | `exec_id, order_id, qty` | First check the execution ID. If seen with the same order and quantity, skip the fill even if the order no longer exists. If seen with different values, state is unknown. Otherwise require a `working` or `pending_cancel` order, with fill qty at most its leaves. Add side times qty to position, subtract qty from leaves, remember the execution, and remove a fully filled order. |

[OWNER] Every delta other than `submit` and an exact duplicate fill needs an existing order in a permitted phase. An invalid transition requires fresh authoritative evidence before any admission. Used intent IDs in the final state include both the snapshot/replayed IDs and `sent_intent_ids`. The local list is consulted for admission after replay, so a journal `submit` that also appears in the durable local list is valid. A pending cancellation reserves leaves until an actual cancel acknowledgement or fill releases them.

## Admission, outputs and precedence

[OWNER] Before optional extensions return exactly `{action, reason, position_qty, position_adjustment_qty, buy_leaves_qty, sell_leaves_qty, send_qty}`. For the first five reasons below return null for the four position and outstanding fields. Otherwise return the reconciled signed position and `position_qty - local_position_qty`, plus the sum of unsigned outstanding buy and sell leaves of all phases respectively. Return `send_qty` equal to intent qty only for `approved`. Every other reason returns zero send quantity. There is no automatic clipping or resizing.

[OWNER] These are all accepted string-valued results. Use the first matching `reason` from this list, including when several conditions hold. `action` is exactly `send` for `approved` and `hold` for every other reason, with no independent choice.

1. `disconnected`: there is no usable current connection.
2. `missing_snapshot`: no eligible snapshot for the current connection.
3. `sequence_gap`: required delta coverage is incomplete. This takes precedence over conflicting copies or invalid transitions.
4. `unknown_state`: a relevant sequence conflicts or a replayed transition is invalid.
5. `stale_state`: the watermark is absent, ineligible or older than the age limit.
6. `pending_ack`: an outstanding submission still awaits acknowledgement, so admission is inhibited even if its size is known.
7. `duplicate_intent`: the new intent ID is used or recorded as sent.
8. `outside_session`: the decision is outside the supplied session interval.
9. `reversal_risk`: for `reduce`, position must be nonzero, the intent must oppose it, and same-side outstanding leaves plus requested qty must be at most the absolute position. For `entry`, position must be flat or on the intent side and opposite-side outstanding leaves must be zero. Failure of the applicable condition triggers this reason.
10. `size_limit`: for `entry` only, absolute position plus same-side outstanding leaves plus requested qty exceeds `max_position_qty`. Reductions that pass the previous checks may be sent even if existing exposure exceeds the cap.
11. `approved`: the request passed every preceding check. This value also applies after snapshot reconciliation or retransmission recovery if no gate blocks the intent.

[OWNER] q19 is risk-critical. Mandatory checks cover admission on invalid state, authorized aggregate size, duplicate executions, unintended reversals, partial fills and outstanding leaves, authoritative position reconciliation, and fail-safe behavior when freshness or order state is uncertain. Every mandatory assertion must pass. The code budget is 8192 tokens and the grader timeout is 300 seconds.

## Control and accounting extensions [OWNER]

[OWNER] Optional `controls` (default empty) is a separate complete stream across all epochs.
Each record has event_time_ns, recv_time_ns, unique integer serial, and kind
`halt` or `release`. Apply visible controls in increasing serial order without
any age, session or connection filter. Start enabled. A halt latches inhibition
until an authoritative release (all releases here are authoritative). While
inhibited, insert reason `inhibited` immediately after `stale_state` and before
`pending_ack`. Hold both modes with zero send quantity. Still replay all visible
eligible reports, even very old fills, and report known balances. Watermark
freshness gates admission only. Never expire a report or a halt.

[OWNER] Only when input contains integer `mark_ticks`, add exactly one key
`accounting`. Return null there for the first five reasons. Otherwise report
the following integer fields, before any recommended send. In these fixtures
the selected snapshot starts flat with empty execution history. Each fill
also carries integer `price_ticks` relative to the same fixed zero as the mark.
Include price in execution identity. Count each unique execution once.
No fill crosses through zero. Maintain average cost in cents per contract.
On increases use the quantity-weighted mean entry value, rounded down to an
integer number of cents with floor division (`//`). On reductions
realise closed quantity times (exit value minus average) times prior position
sign. Retain the average on partial exits and reset it to zero when flat.
`unrealised_cents` is computed from that integer average.

- `average_cents` is the current average. `realised_cents` accumulates gross closed gains.
- `unrealised_cents` is signed position times (mark value minus average).
- `gross_cents` sums both gains. `cost_cents` charges 625 cents per executed
  contract per side, all inclusive. `net_cents` subtracts costs from gross.
- `risk_cents` is the loss on the current position for a one-tick adverse move,
  excluding fees and outstanding orders. It is a scenario measure.

## Provenance

[OWNER] EVIDENCE-REGISTER Q19, E10 (PARTIAL). Reuse the bridge's fail-closed
recovery principle. The local p1-rc2/vectors.json manifest (SHA-256
d7db9303f95dedd806ef28d58cc6d64da03c7f778f7448e22b26093363fd5b77)
lists 66 negative feed vectors, including epoch mismatch and snapshot
interleaving. Their expected instrument clearing is a behavioural reference
only. The scored journal adds explicit order transitions, durable identities,
snapshot reconciliation, admission and accounting. E01 and E02 on_mbo
describe market data and cannot establish private order status.

[EXCHANGE] Outright ES tick value is 1250 cents per contract per BASELINE.md
and [CME contract specifications](https://www.cmegroup.com/markets/equities/e-mini-sandp500/contract-specifications.html).
[OWNER] Split E03 label_outcomes.py's one-tick round trip evenly between sides.
Emergency inhibition and controlled recovery are mandatory risk checks.
The grader checks both calls with fresh identical inputs in one module.
Return only the fenced module, with no extra blocks or prose.

## Boundaries

[OWNER] No [VENDOR] equivalence is asserted. The Rithmic wire mapping,
execution identity guarantees, snapshot atomicity, correction handling and
actual emergency protocol are unspecified and outside grading. No trade busts
or replacement increases occur in this exercise. No [EMPIRICAL] performance
claim or [HYPOTHESIS] about fill probability enters the decision.
