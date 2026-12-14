# Q02 — sequence-gap detection, snapshot recovery, deterministic replay

## Objective and contract

The candidate implements `solve(events, snapshots, decision_time_ns) -> dict` in one fenced Python module. The
module reconstructs an order book from the owner-defined synthetic event contract in `task.json`.

## Provenance

- [OWNER] Q02 is the assignment registered in `EVIDENCE-REGISTER.md` section 2 ("Q02 gap detection / replay"); the
  register has rows for Q01–Q20 only, and this task builds on that existing row rather than inventing a later one.
- [OWNER] E02 (`evidence/flow_engine.py`, `on_mbo` and the book update helpers) is reused only for the
  per-order book-update model (add/modify/cancel of individual orders); E02's `on_mbo` has no sequence or gap
  handling, so the sequence-gap and discontinuity recovery discipline in this task is an `[OWNER]` synthetic
  requirement, not an E02 capability. E10 (`/home/joe/repos/rithmic-nt8-bridge`, order lifecycle and
  reconnect/reconciliation behaviour, `evidence/p1-rc2/vectors.json`) is reused as the
  reconnect/reconciliation motivation for requiring recovery evidence before continuing.
- [EXCHANGE] MDP 3.0 per-channel packet sequence numbers and the rule that a missed sequence requires recovery
  before trusting the book are recorded in `BASELINE.md` ("Market data — MDP 3.0 and MBO").
- [VENDOR] The real tag-level recovery protocol is not in our evidence. This task therefore uses an
  owner-defined synthetic snapshot/event shape and makes no claim that it is a CME, Rithmic, Bookmap, Flow42,
  TTW or NinjaTrader wire format. No commercial detector output is graded.

## Boundaries

- [EXCHANGE] MDP 3.0 sequence-gap recovery motivates the discipline only; the JSON event and snapshot schemas,
  fields and transition rules are synthetic `[OWNER]` definitions, not a vendor wire layout.
- [VENDOR] Rithmic bridge reconnect/reconciliation evidence is behavioural context. The actual Rithmic recovery
  messages and lifecycle timing are outside the scored interface; no vendor equivalence is claimed.
- [OWNER] Every field, timestamp rule, duplicate identity, snapshot authority rule, transition, status/reason
  vocabulary, precedence and output shape below is a supplied requirement of this offline replay API.
- [EMPIRICAL] Fixtures are synthetic; the packet supplies no linked capture of proprietary market data for this
  task, and no corpus frequency or held-out marker data is consumed or encoded.
- [HYPOTHESIS] Any predictive or trading use of the reconstructed book is outside scope. The task grades only
  deterministic reconstruction and abstention on missing recovery evidence.

## Synthetic fields and rules

Events are dictionaries with integer `seq`, string `kind` (`add`, `modify`, `cancel`), string `order_id`, string
`side` (`B` or `A`), integer `price_tick` (negative, zero or positive), integer `qty`, integer `event_time_ns`,
integer `recv_time_ns`, integer `decision_time_ns`, and string `session_id`. Prices are integer ticks and
quantities are integer contracts `[OWNER]`; no floating-point arithmetic is used. The input list is intentionally
out of order.

### Eligibility and causality

An event is eligible only when **both** `recv_time_ns <= decision_time_ns` (the call horizon) and the event's own
`decision_time_ns <= decision_time_ns`. `event_time_ns` is descriptive only and may never admit an event whose
receive time or decision time exceeds the horizon. Events failing either clock are ignored before duplicate
checking and replay. If no events are eligible, return exactly:

```json
{"status": "abstain", "reason": "no_data", "last_seq": null, "duplicate_count": 0,
 "sessions": [], "bids": [], "asks": []}
```

### Deduplication and precedence

Duplicate identity is every field except `recv_time_ns`. Among eligible events, the same `seq` with all other
fields equal is one retransmitted event: it is replayed once and each extra copy increments `duplicate_count`;
the later arrival is ignored. If the same `seq` differs in any field other than `recv_time_ns`, return exactly
`{"status": "abstain", "reason": "conflicting_duplicate"}`. The duplicate/conflict check runs over the whole
eligible stream before sequence replay, so `conflicting_duplicate` takes precedence over `unrecovered_gap` and
over an invalid transition encountered during replay. A non-integer `seq` returns
`{"status": "abstain", "reason": "invalid_transition"}`, but this non-integer-`seq` check runs
only after the whole-stream duplicate/conflict check, so `conflicting_duplicate` takes precedence
over non-integer-`seq` `invalid_transition` regardless of input order. Unique eligible events are sorted by `seq`.

### Bootstrap, snapshots and gaps

The first unique eligible event bootstraps the replay: its sequence becomes the expected sequence, so no
initial prefix or snapshot is required and there is no gap before it.

A snapshot is an owner-defined recovery fixture: `{snapshot_seq: integer, orders: [{order_id, side, price_tick,
qty}], session_id: string}`. It is authoritative through `snapshot_seq`. Multiple supplied snapshots with the
same `snapshot_seq` are identical by construction; treating any identical copy as the same snapshot is correct.

If the next sequence is missing, recovery is valid only when a supplied snapshot has
`snapshot_seq == next_event_seq - 1`. A supplied snapshot is usable only when every order has a unique string
`order_id`, side `B` or `A`, integer `price_tick`, and positive integer `qty`. A matching snapshot that omits
`orders` is usable and is treated as an empty book; a matching snapshot that omits `session_id` is usable and
contributes no `session_id` to `sessions`. On recovery, replace the **entire**
book with that snapshot's orders (do not merge with pre-gap orders), add the snapshot's `session_id` to
`sessions` when present, set the expected sequence to `snapshot_seq + 1`, and continue. If no snapshot has the exact required
`snapshot_seq`, or the matching snapshot is malformed/unusable, return exactly
`{"status": "abstain", "reason": "unrecovered_gap"}`. Gap handling precedes applying that event's transition, so
`unrecovered_gap` takes precedence over the event's own `invalid_transition`.

### Transitions and invalid conditions

Apply `add` by creating a new order (an existing `order_id` is invalid), `modify` by replacing the order's
`side`, `price_tick` and `qty` (a side change is permitted and replaces the old side), and `cancel` by removing
an existing order. Any invalid transition — duplicate `add`, `modify` or `cancel` of a missing order, non-positive
or non-integer `qty`, malformed side/price, non-string `order_id`, unknown `kind`, or non-integer `seq` — returns
exactly `{"status": "abstain", "reason": "invalid_transition"}`.

## Output contract and string vocabulary

A successful replay returns exactly these keys:

- `status`: `"complete"` or `"recovered"` (`"recovered"` if at least one snapshot was applied).
- `last_seq`: the last replayed sequence (an integer).
- `duplicate_count`: number of ignored exact retransmissions (an integer).
- `sessions`: sorted unique explicit `session_id` strings from applied events and any applied snapshot.
- `bids` and `asks`: sorted ascending by `price_tick` as `[price_tick, aggregate_qty]` pairs, summing quantities
  of all orders at each price level on that side.

The only other accepted outputs are abstentions, which return exactly two keys `status` and `reason` (with
`status` always `"abstain"`), except `no_data` which uses the full shape shown above. Accepted `reason` strings
are exactly `no_data`, `conflicting_duplicate`, `unrecovered_gap`, and `invalid_transition`. Precedence is:
`no_data` when nothing is eligible; then `conflicting_duplicate`/non-integer `seq` during eligibility
deduplication; then replay in sequence order, where `unrecovered_gap` precedes an event's
`invalid_transition`. Success precedence is `recovered` over `complete`.

## Session clocks and fixtures

Explicit `session_id` values are authoritative. The event schema has no local wall-clock or local-time field;
candidates must not infer session boundaries from timestamps, and the grader tests distinct explicit session IDs
rather than local-time text. Fixtures cover out-of-order input, exact retransmission, conflicting duplicate,
missing sequence with matching and mismatched snapshots, malformed snapshot, unrecovered gap, bootstrap at a
nonzero sequence, cancel, same-price quantity aggregation, negative/zero price ticks, modify replacing side,
invalid transitions, empty/late streams, and both sides of the receive/decision horizon and snapshot-sequence
thresholds.

## Risk and budget

This is not a risk-critical assignment. `max_tokens` is 8192 and the grader timeout is 300 seconds. The shared
grader calls `solve` twice per case in one isolated process with fresh inputs and requires both results to match
the exact expected dictionary. Integer ticks and contracts are `[OWNER]`; there is no money/cent field in this
task's API.
