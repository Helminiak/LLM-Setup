# q19 — Synthetic order lifecycle and position reconciliation

[OWNER] Implement `reconcile(data)` in Python. Your entire answer must be one ```python fenced block containing the module defining that function. Return a plain dictionary using strings, integers and null (`None`). The grader passes a decoded fixture to the function. Use Python built-ins, `copy.copy`, `copy.deepcopy`, or public computation helpers from `bisect`, `collections`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator` and `typing`. Use exact integer arithmetic with no file access, network, processes, environment access or interpreter introspection. The decision recommends at most one send. The exercise does not transmit orders.

## Synthetic boundary

[OWNER] q19 grades ledger reconstruction and admission against a normalized synthetic journal. Record names, sequence and epoch meanings, snapshot atomicity, replay identity and lifecycle transitions are supplied exercise rules. A passing solution demonstrates conformance to this synthetic contract. Vendor integration assessment needs verified `rithmic-nt8-bridge` evidence for the Rithmic wire/API mapping, acknowledgement and fill ordering, fill identity and replay across reconnects, cancel/replace races, and snapshot synchronization. Those questions are supplied here as context for the boundary. The graded submission is the Python module. The exercise uses integer contract quantities and consumes no prices or monetary P&L.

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
| `cancel_reject` | `order_id` | `pending_cancel` becomes `working` with its current leaves. |
| `reduce_ack` | `order_id, leaves_qty` | A `working` order's leaves become the supplied strictly smaller positive quantity. |
| `fill` | `exec_id, order_id, qty` | First check the execution ID. If seen with the same order and quantity, skip the fill even if the order no longer exists. If seen with different values, state is unknown. Otherwise require a `working` or `pending_cancel` order, with fill qty at most its leaves. Add side times qty to position, subtract qty from leaves, remember the execution, and remove a fully filled order. |

[OWNER] Every delta other than `submit` and an exact duplicate fill needs an existing order in a permitted phase. For a new execution on a `pending_ack` order, hold with `unknown_state`. This is the synthetic journal's acknowledgement-order rule. Vendor delivery order and any adapter normalization would need separate verification. An invalid transition requires fresh authoritative evidence before any admission. Track journal-used IDs separately from `sent_intent_ids`, and consult the latter after replay. A journal `submit` that also appears in the durable local list is valid. A pending cancellation reserves leaves until a cancel acknowledgement or fill releases them. A rejected cancel preserves the remaining leaves, including any reduction from fills during the pending cancel.

## Admission, outputs and precedence

[OWNER] Return exactly `{action, reason, position_qty, position_adjustment_qty, buy_leaves_qty, sell_leaves_qty, send_qty}`. For the first five reasons below return null for the four position and outstanding fields. Otherwise return the reconciled signed position and `position_qty - local_position_qty`, plus the sum of unsigned outstanding buy and sell leaves of all phases respectively. Return `send_qty` equal to intent qty only for `approved`. Every other reason returns zero send quantity. There is no automatic clipping or resizing.

[OWNER] These are all accepted string-valued results. Use the first matching `reason` from this list, including when several conditions hold. `action` is exactly `send` for `approved` and `hold` for every other reason, with no independent choice.

1. `disconnected`: there is no usable current connection.
2. `missing_snapshot`: no eligible snapshot for the current connection.
3. `sequence_gap`: required delta coverage is incomplete. This takes precedence over conflicting copies or invalid transitions.
4. `unknown_state`: a relevant sequence conflicts, a replayed transition is invalid, or a durable sent ID other than the requested intent ID is absent from the snapshot and replayed submit IDs. The latter send has unknown order state and quantity. If the requested intent is the sole unmatched sent ID, the duplicate gate still blocks it at step 7 when reached.
5. `stale_state`: the watermark is absent, ineligible or older than the age limit.
6. `pending_ack`: an outstanding submission still awaits acknowledgement, so admission is inhibited even if its size is known.
7. `duplicate_intent`: the new intent ID is used or recorded as sent.
8. `outside_session`: the decision is outside the supplied session interval.
9. `reversal_risk`: for `reduce`, position must be nonzero, the intent must oppose it, and same-side outstanding leaves plus requested qty must be at most the absolute position. For `entry`, position must be flat or on the intent side and opposite-side outstanding leaves must be zero. Failure of the applicable condition triggers this reason.
10. `size_limit`: for `entry` only, absolute position plus same-side outstanding leaves plus requested qty exceeds `max_position_qty`. Reductions that pass the previous checks may be sent even if existing exposure exceeds the cap.
11. `approved`: the request passed every preceding check. This value also applies after snapshot reconciliation or retransmission recovery if no gate blocks the intent.

[OWNER] q19 is risk-critical. Mandatory checks cover admission on invalid state, authorized aggregate size, duplicate executions, unintended reversals, partial fills and outstanding leaves, authoritative position reconciliation, and fail-safe behavior when freshness or order state is uncertain. Every mandatory assertion must pass. The code budget is 8192 tokens and the grader timeout is 300 seconds.
