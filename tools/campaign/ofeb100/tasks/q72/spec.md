# Q72 — Duplicate prevention across a process restart

[HYPOTHESIS] After a process crash and restart, an execution gateway can redeliver execution records that were already recorded before the crash, and can also deliver the same new record more than once. A durable ledger is persisted across the restart. The restarted process must apply each execution exactly once, rebuild the account state from the durable ledger, and reject a replay whose payload conflicts with the durable record.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `process(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader invokes `process(packet)` twice on fresh copies of each packet in one process and compares both results. The second call represents a fresh process restarted from the durable `ledger` with no in-memory state carried over from the first call; it must return the same result as the first call. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `fee_per_contract_cents` is a non-negative integer fee charged once per applied contract of each unique execution.
- `ledger` is a list of execution records `[exec_id, seq, side, qty, price_tick]` that were durably persisted before the restart. It may be empty.
- `incoming` is a list of execution records `[exec_id, seq, side, qty, price_tick]` delivered to the restarted process. It may be empty, and it may contain records already present in `ledger` or repeated records.

A record's fields: `exec_id` is a positive integer identifying the execution, unique in the durable ledger; `seq` is a non-negative integer sequence number; `side` is `"buy"` or `"sell"`; `qty` is a positive integer in contracts; `price_tick` is an integer execution price in ticks. For an `outright` leg `price_tick` must be positive; for a `calendar_spread` leg `price_tick` may be zero or negative because a calendar spread can trade at a zero or negative price. `seq` values may tie; chronological order for accounting is ascending by `(seq, exec_id)`.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert a tick price difference to cents with `tick_cents` for `leg`: outright 1250, calendar_spread 250. All money values are integer cents.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "applied": list, "duplicates": list, "position": int, "realized_pnl_cents": int, "fees_cents": int, "net_realized_cents": int}`. For each early return, every integer field is 0 and both lists are empty.

1. If `fee_per_contract_cents` is not an integer or `fee_per_contract_cents < 0`, or any record in `ledger` or `incoming` is not a five-element list, or any of its numeric fields (`exec_id`, `seq`, `qty`, `price_tick`) is not an integer (booleans are not integers), or has `exec_id <= 0`, `seq < 0`, `side` neither `"buy"` nor `"sell"`, `qty <= 0`, or has `price_tick <= 0` while `leg` is `"outright"`, return status `"invalid"`.
2. If two records in `ledger` share the same `exec_id`, return status `"corrupt_ledger"`. The durable ledger may not contain duplicate execution identities, whether or not their payloads match.
3. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.
4. If an `incoming` record has an `exec_id` present in `ledger` and any of `(seq, side, qty, price_tick)` differs from the ledger record, or two `incoming` records share an `exec_id` and differ in any of `(seq, side, qty, price_tick)`, return status `"conflict"`. Identical repeated records are duplicates, not conflicts.
5. Otherwise status is `"ok"`, and:

- The `ledger` records are authoritative and always retained. An `incoming` record is skipped as a duplicate when its `exec_id` appears in `ledger` or when an earlier `incoming` record with the same `exec_id` was retained. Because rule 4 has already rejected differing payloads, all copies of a skipped `exec_id` are identical.
- `applied` is the ascending list of `exec_id` values from `incoming` that were retained (not present in `ledger`), each once.
- `duplicates` is the ascending list of unique `exec_id` values for which at least one `incoming` record was skipped because it was already in `ledger` or repeated an earlier retained `incoming` record. An `exec_id` appears in both `applied` and `duplicates` only when `incoming` contained it more than once: once retained and at least once ignored.
- The unique executions to account are all `ledger` records plus one copy of each applied incoming record. Process them in ascending `(seq, exec_id)` order, independent of the order of the input lists.
- Maintain open lots FIFO: a `"buy"` closes open short lots first, then any remainder opens a long lot; a `"sell"` closes open long lots first, then any remainder opens a short lot. Matching against open lots is first-in-first-out. Realised P&L in cents for matching `m` contracts between a lot opened at `open_tick` and a closing fill at `close_tick` is `(close_tick - open_tick) * m * tick_cents * lot_sign`, where `lot_sign` is `+1` for a long lot and `-1` for a short lot.
- `realized_pnl_cents` is the sum of realised matching P&L over all unique executions; `position` is signed remaining contracts (long positive, short negative) after all unique executions.
- `fees_cents` is `fee_per_contract_cents` multiplied by the sum of `qty` over all unique executions (each `exec_id` charged once, never for a skipped duplicate); `net_realized_cents = realized_pnl_cents - fees_cents`.

[OWNER] `status` takes only `"invalid"`, `"corrupt_ledger"`, `"unknown_leg"`, `"conflict"`, `"ok"`, with the precedence of the numbered rules above. On `"ok"`, `position` and all cents fields are exact integers, and the same packet replayed after a restart produces the same result without double counting.

## Provenance

[OWNER] Q72 builds on the operational-reliability register without claiming any vendor wire protocol. Reused directly: E10 Rithmic bridge (`/home/joe/repos/rithmic-nt8-bridge`) supplies the order-lifecycle, reconnect and reconciliation concern and the existence of `evidence/p1-rc2/vectors.json`; its wire semantics are not reproduced here. E02 `flow_engine.py` supplies the causal-clock discipline (events are ordered on the clock that produced them and evaluated deterministically, here ascending `(seq, exec_id)`), and the point-in-time reconstruction of state from a recorded stream. E03 `label_outcomes.py` is not a source for the accounting rules: it uses floating-point tick values (`TICK = 0.25`, `COST = 1.0` ticks), has no integer-cent accounting and no calendar-spread handling, so nothing here is attributed to it. The integer-cent arithmetic, the 5000-cent point value and the 1250/250 tick split are `[OWNER]`/`[EXCHANGE]` rules of this task, and the fee-once-per-unique-execution rule is `[OWNER]`. E04 `aggregate.py` supplies the rule that definitions are fixed before evaluation and that every record in the stated universe is accounted for rather than silently dropped; used here as the complete-ledger reconciliation requirement. E08 Bookmap exporter evidence confirms real execution records can be replayed, but no capture format or field is asserted. No Flow.42 component (E01/E05/E06) is used: it does not define execution duplicate prevention. No commercial reference is claimed superior.

[OWNER] Added here and owned by this task rather than presented as market or vendor behaviour: the synthetic packet contract with durable `ledger` and redelivered `incoming`, the closed status vocabulary and its precedence, the unique-key rule for the durable ledger, the identical-versus-conflicting replay distinction, the FIFO lot accounting, the exact fee-once rule, and the explicit statement that the second grader call represents a fresh process restarted from the durable ledger. The exercise does not define or implement Rithmic's wire framing, acknowledgement timing, or reconnect handshake.

## Boundaries

[OWNER] All packets, execution records, sequence numbers, prices, fees and durable ledgers are synthetic. No real account, order, licensed market data, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value 5000 cents, outright minimum tick 1250 cents and calendar-spread minimum tick 250 cents follow the CME ES contract specification recorded in BASELINE.md. No exchange rule about execution redelivery, sequence numbering or ledger persistence is asserted.
[VENDOR] The Rithmic bridge is cited only as the source of the reconciliation concern (E10); its actual wire acknowledgement, replay and reconnect semantics are unverified here and are outside the scored interface. Flow.42, TTW and Bookmap behaviour is not asserted or approximated. No equivalence or superiority claim is made.
[EMPIRICAL] No measured duplicate rate, replay latency, crash-recovery time or fee schedule is supplied; `fee_per_contract_cents` is a per-packet input, not a calibrated constant.
[HYPOTHESIS] That an execution gateway can redeliver records after restart, that `exec_id` uniquely identifies an execution, and that a durable ledger is authoritative over in-memory state are unvalidated premises of this synthetic exercise; the task grades only faithful once-only accounting, state reconstruction and conflict rejection.
