# Q94 — Recovery that must not double-count

[HYPOTHESIS] A recovery process that replays an exchange journal over a recovered snapshot must be idempotent: replaying a recovered record must not apply its fills a second time. Within a session, a recovery that re-applies an already-applied fill (or an already-applied recovery batch) must be rejected rather than counted again. Fill identifiers are session-scoped: the same numeric fill identifier arriving in a genuinely new session is a new execution and must not be rejected merely because an earlier session used that identifier. A durable snapshot is authoritative, and its open lots must agree with its reported position.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `recover(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `recover` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with exactly these five keys. All numbers are integers; booleans are not integers.

- `session_id` is a positive integer identifying the target session being recovered into.
- `leg` is a string; the only valid values are `"outright"` and `"calendar_spread"`. Any other value (including a non-string) is an unknown leg, not a structural invalidity.
- `fee_per_contract_cents` is a non-negative integer fee charged once per applied contract of each unique incoming fill.
- `snapshot` is a dict with exactly these seven keys:
  - `session_id`: positive integer identifying the session the snapshot was taken in;
  - `position`: signed integer contracts (long positive, short negative);
  - `realized_pnl_cents`: integer cumulative realised P&L in cents;
  - `fees_cents`: non-negative integer cumulative fees in cents;
  - `applied_fill_ids`: list of positive integers, the fill identifiers already applied in the snapshot's session; it may be empty and may be unordered;
  - `applied_recovery_ids`: list of positive integers, the recovery batch identifiers already applied in the snapshot's session; it may be empty and may be unordered;
  - `open_lots`: list of open lot records `[side, qty, price_tick]` in FIFO order, oldest first; it may be empty. `side` is `"long"` or `"short"`, `qty` is a positive integer, `price_tick` is an integer. For an `outright` leg `price_tick` must be positive; for a `calendar_spread` leg `price_tick` may be zero or negative.
- `recovery` is a dict with exactly these two keys:
  - `recovery_id`: a positive integer identifying this recovery batch;
  - `fills`: a list (possibly empty) of incoming fill records, each a five-element list `[fill_id, seq, side, qty, price_tick]` with `fill_id` a positive integer, `seq` a non-negative integer, `side` `"buy"` or `"sell"`, `qty` a positive integer, and `price_tick` an integer. For an `outright` leg `price_tick` must be positive; for a `calendar_spread` leg `price_tick` may be zero or negative. The list may be unordered and may contain the same `fill_id` more than once.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert a tick price difference to cents with `tick_cents` for `leg`: outright 1250, calendar_spread 250. All money values are integer cents.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "applied_fill_ids": [int], "duplicate_fill_ids": [int], "position": int, "realized_pnl_cents": int, "fees_cents": int, "net_realized_cents": int, "realized_pnl_sign": int, "net_realized_sign": int}`. Every returned integer list is sorted ascending with unique values; an empty list is `[]`. For every early return in rules 1–6, all four integer fields `position`, `realized_pnl_cents`, `fees_cents`, `net_realized_cents` and both sign fields are `0`, and both integer lists are `[]`.

1. **Structural invalidity.** If any of the following holds, return status `"invalid"`, reason `"invalid"`. Every non-conforming input must return this dict and must not raise. Conditions, each independently sufficient:
   - `packet` is not a dict;
   - the top-level key set is not exactly the five required keys (a required key missing or an unknown extra key present);
   - `session_id` is not an integer (including a boolean) or is not positive;
   - `fee_per_contract_cents` is not an integer (including a boolean) or is negative;
   - `snapshot` is not a dict, or its key set is not exactly the seven required keys;
   - `snapshot.session_id` is not an integer (including a boolean) or is not positive;
   - `snapshot.position` or `snapshot.realized_pnl_cents` is not an integer (including a boolean);
   - `snapshot.fees_cents` is not an integer (including a boolean) or is negative;
   - `snapshot.applied_fill_ids` or `snapshot.applied_recovery_ids` is not a list, or contains an element that is not an integer (including a boolean) or is not positive;
   - `snapshot.open_lots` is not a list, or a lot is not a three-element list, or a lot side is not `"long"` or `"short"`, or a lot `qty` is not a positive integer (including a boolean), or a lot `price_tick` is not an integer (including a boolean), or `leg == "outright"` and a lot `price_tick <= 0`;
   - `recovery` is not a dict, or its key set is not exactly the two required keys;
   - `recovery.recovery_id` is not an integer (including a boolean) or is not positive;
   - `recovery.fills` is not a list, or a fill is not a five-element list, or a fill `fill_id` is not a positive integer (including a boolean), or `seq` is not a non-negative integer (including a boolean), or `side` is neither `"buy"` nor `"sell"`, or `qty` is not a positive integer (including a boolean), or `price_tick` is not an integer (including a boolean), or `leg == "outright"` and `price_tick <= 0`.
2. **Corrupt snapshot.** If `snapshot.applied_fill_ids` contains a repeated value, or `snapshot.applied_recovery_ids` contains a repeated value, or `snapshot.open_lots` contains both a `"long"` and a `"short"` lot, or the signed sum of `snapshot.open_lots` (long lots positive, short lots negative) differs from `snapshot.position`, return status `"corrupt_snapshot"`, reason `"corrupt_snapshot"`.
3. **Unknown leg.** If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`, reason `"unknown_leg"`.
4. **Already-applied recovery batch.** Let `same_session` be `packet.session_id == snapshot.session_id`. If `same_session` and `recovery.recovery_id` appears in `snapshot.applied_recovery_ids`, return status `"duplicate_recovery"`, reason `"duplicate_recovery"`. Replaying a recovered recovery batch in a new session is not this condition.
5. **Conflicting fill identity.** Group `recovery.fills` by `fill_id`. If two records with the same `fill_id` differ in any of `(seq, side, qty, price_tick)`, return status `"conflict"`, reason `"conflict"`. Identical repeated records are not a conflict.
6. **Already-applied fill in the same session.** If `same_session` and any `fill_id` in `recovery.fills` appears in `snapshot.applied_fill_ids`, return status `"duplicate_fill"`, reason `"duplicate_fill"`. The same numeric `fill_id` in a genuinely new session (`same_session` false) is not rejected and is accounted as a new fill. A recovery with a new `recovery_id` that nevertheless re-applies an already-applied fill in the same session is rejected by this rule.
7. **Recovery accepted.** Otherwise status is `"ok"`, reason `"ok"`, and:
   - Duplicate identical fill records within `recovery.fills` collapse to one fill per `fill_id`. `applied_fill_ids` is the ascending list of unique `fill_id` values from `recovery.fills`. `duplicate_fill_ids` is the ascending list of unique `fill_id` values that occur more than once in `recovery.fills`.
   - Unique incoming fills are processed in ascending `(seq, fill_id)` order, independent of input order.
   - Start from the snapshot state: `position = snapshot.position`, `realized_pnl_cents = snapshot.realized_pnl_cents`, `fees_cents = snapshot.fees_cents`, and the snapshot open lots in FIFO order.
   - Maintain open lots FIFO. A `"buy"` closes open short lots first, then any remainder opens a long lot; a `"sell"` closes open long lots first, then any remainder opens a short lot. Matching against open lots is oldest-first. For matching `m` contracts between a lot opened at `open_tick` and a closing fill at `close_tick`, realised P&L in cents is `(close_tick - open_tick) * m * tick_cents * lot_sign`, where `lot_sign` is `+1` for a long lot and `-1` for a short lot.
   - `position` is signed remaining contracts after all unique incoming fills. `realized_pnl_cents` is the snapshot realised P&L plus all realised matching P&L over unique incoming fills.
   - `fees_cents` is `snapshot.fees_cents + fee_per_contract_cents * sum(qty over unique incoming fills)`; each unique `fill_id` is charged once, never for a skipped identical duplicate.
   - `net_realized_cents = realized_pnl_cents - fees_cents`.
   - `realized_pnl_sign` is `1` when `realized_pnl_cents > 0`, `-1` when `< 0`, `0` when `== 0`; `net_realized_sign` is defined the same way on `net_realized_cents`.

[OWNER] `status` takes only `"invalid"`, `"corrupt_snapshot"`, `"unknown_leg"`, `"duplicate_recovery"`, `"conflict"`, `"duplicate_fill"`, `"ok"`; `reason` takes `"invalid"`, `"corrupt_snapshot"`, `"unknown_leg"`, `"duplicate_recovery"`, `"conflict"`, `"duplicate_fill"`, `"ok"` respectively, with the precedence of rules 1–7 above. The result must be independent of input list order and must be identical when the same packet is replayed in a fresh call. Accounting must not double count a replayed fill or a repeated identical fill.

## Provenance

[OWNER] No evidence-register Q-row exists for Q94: the register's assignment table has rows for Q01–Q20 only, and no row is invented for Q94; reuse and gap are stated inline here. Reused directly as discipline only: E10 Rithmic bridge (`/home/joe/repos/rithmic-nt8-bridge`) supplies the reconnect and authoritative-reconciliation concern and the existence of `evidence/p1-rc2/vectors.json`; its wire semantics are not reproduced or claimed here. E02 `flow_engine.py` supplies causal-clock and point-in-time order-flow processing discipline only; deterministic `(seq, fill_id)` ordering and snapshot-plus-journal replay are `[OWNER]` rules of this exercise, not an E02 replay capability. E04 `aggregate.py` supplies the rule that definitions are fixed before evaluation (its `--i-have-frozen-the-definitions` gate) and the statistical-screen methodology; the explicit listing of applied versus duplicate fills is an `[OWNER]` accounting rule here, not an E04 capability. E08 Bookmap exporter evidence records MBO capture content only (73 % of TRADE records carry aggressor and passive order IDs; `execution_start/end` groups 391,764 aggressor orders in a 5.9 h session); it does not evidence replay, and no replay behaviour, capture field or wire format is asserted from it. E03 `label_outcomes.py` is not cited as a source for any arithmetic here: it works in floating-point ticks (`TICK = 0.25`, `COST = 1.0`), has no integer-cent accounting and no calendar-spread handling. Integer-cent arithmetic, the 5000-cent point value and the 1250/250 outright/spread tick split are `[OWNER]`/`[EXCHANGE]` campaign rules, never an E03 capability. E01/E05 Flow.42 and theory-of-operation material are not an oracle: no commercial detector defines or certifies recovery idempotency, and no equivalence or superiority claim is made.

[OWNER] Added here and owned by this task rather than presented as market or vendor behaviour: the synthetic recovery packet, the snapshot/journal split, the deterministic `(seq, fill_id)` ordering and snapshot-plus-journal replay procedure, the session-scoped identity rule for fill and recovery identifiers, the session-versus-replay distinction that permits reuse in a genuinely new session while rejecting re-application in the same session, the corrupt-snapshot consistency checks, the FIFO lot accounting, the fee-once-per-unique-fill rule, the sign encodings and the closed status/reason vocabulary with precedence. The exercise does not implement or verify Rithmic's actual wire framing, acknowledgement timing or reconnect handshake.

## Boundaries

[OWNER] All packets, snapshots, open lots, fills, sequence numbers, prices, fees, identities and recovery batches are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records are used. This exercise controls no orders or capital.
[EXCHANGE] ES point value 5000 cents, outright minimum tick 1250 cents and calendar-spread minimum tick 250 cents follow the CME ES contract specification recorded in BASELINE.md. No exchange rule about journal replay, recovery, sequence numbering or trade busting is asserted.
[VENDOR] The Rithmic bridge is cited only as the source of the reconciliation concern (E10); its actual wire acknowledgement, replay and reconnect semantics are unverified here and are outside the scored interface. Flow.42, TTW and Bookmap behaviour is not asserted or approximated. No equivalence or superiority claim is made.
[EMPIRICAL] No measured duplicate rate, recovery latency, replay rate or fee schedule is supplied; `fee_per_contract_cents` is a per-packet input, not a calibrated constant.
[HYPOTHESIS] That a recovery process replays a journal over a snapshot, that an already-applied fill must be rejected in the same session rather than silently deduplicated, and that fill identifiers are session-scoped are stated premises of this synthetic exercise; the task grades faithful application of these stated rules, not any production recovery system.
