# Q85 — Reconstructing an order's full lifecycle for audit

[HYPOTHESIS] An audit must reconstruct one order's complete lifecycle from a raw event feed that can be unordered, duplicated, delayed past the audit cutoff, or internally inconsistent. A reconstruction that trusts arrival order instead of the venue sequence, counts a duplicated execution report twice, applies a record not yet observed at the audit cutoff, or silently drops a missing sequence number is not an auditable record. Every accepted event and every refusal must be accounted for with an explicit reason.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `reconstruct(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `reconstruct` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with the following keys. All numbers are integers (JSON booleans are not integers). Lists may be unordered.

- `order_id` is a positive integer.
- `leg` is a string; the only recognised values are `"outright"` and `"calendar_spread"`.
- `side` is `"buy"` or `"sell"`.
- `quantity` is the original order quantity, a positive integer.
- `limit_tick` is the initial limit price in integer ticks. On an `outright` leg it must be positive; on a `calendar_spread` leg it may be zero or negative.
- `as_of` is the audit cutoff time, an integer `>= 0`.
- `fee_per_contract_cents` is a non-negative integer fee charged once per filled contract.
- `review_qty_threshold` is a non-negative integer threshold on total filled quantity.
- `position_before` is the authoritative signed position in contracts held immediately before this order's first event: positive is long, negative is short, `0` is flat. It is an integer (a boolean is not an integer); any integer is valid.
- `position_balance` is the authoritative signed position in contracts reported for the account at the audit cutoff `as_of`. It is an integer (a boolean is not an integer); any integer is valid.
- `events` is a list of event records `[seq, kind, qty, price_tick, event_time, received_at]`, possibly empty:
  - `seq` is a positive integer; the venue sequence number. The same `seq` may appear more than once only with an identical six-element record.
  - `kind` is one of `"new"`, `"ack"`, `"fill"`, `"replace"`, `"cancel"`, `"reject"`.
  - `qty` is a non-negative integer. For `"fill"` and `"replace"` it must be positive; for the other four kinds it must be `0`.
  - `price_tick` is an integer. For `"fill"` and `"replace"` it must be positive on an `outright` leg (any integer, including zero or negative, on a `calendar_spread` leg); for the other four kinds it must be `0`.
  - `event_time` and `received_at` are integers with `0 <= event_time <= received_at`. `received_at` is the time our audit recorder observed the record.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. `tick_cents` is 1250 for `outright` and 250 for `calendar_spread`. All money values are exact integer cents.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "order_id": int, "final_state": string, "lifecycle": list, "filled_qty": int, "remaining_qty": int, "limit_tick": int, "fill_count": int, "duplicate_count": int, "future_count": int, "net_cash_cents": int, "fees_cents": int, "average_fill_num": int, "average_fill_den": int, "requires_review": int}`.

1. **Invalid inputs.** All input validation precedes every other rule. If any condition below holds, return status `"invalid"`, reason `"invalid"`, and the zero-result dict of rule 10; never raise. Future records (`received_at > as_of`) receive only the six-element record-shape and non-negative-integer `received_at` checks: they are counted in `future_count` and are not otherwise validated, are excluded from duplicate conflict validation, and never affect any reconstruction field. Among visible records (`received_at <= as_of`), duplicate identity is `(seq, kind, qty, price_tick, event_time)`; `received_at` is the recorder's observation clock and is not part of duplicate identity, so a later redelivery of the same venue record is an identical repeat that collapses as a duplicate rather than conflicting.
   - `order_id` is not an integer strictly greater than `0`;
   - `as_of` is not an integer `>= 0`;
   - `leg` is not a string;
   - `side` is not `"buy"` or `"sell"`;
   - `quantity` is not an integer `> 0`;
   - `limit_tick` is not an integer, or `leg == "outright"` and `limit_tick <= 0`;
   - `fee_per_contract_cents` is not an integer `>= 0`;
   - `review_qty_threshold` is not an integer `>= 0`;
   - `position_before` is not an integer (a boolean is not an integer);
   - `position_balance` is not an integer (a boolean is not an integer);
   - `events` is not a list;
   - an event record is not a six-element list;
   - an event `seq` is not an integer `> 0`;
   - an event `kind` is not a string in `{"new", "ack", "fill", "replace", "cancel", "reject"}`;
   - an event `qty` or `price_tick` is not an integer (a boolean is not an integer);
   - an event `event_time` is not an integer `>= 0`;
   - an event `received_at` is not an integer `>= 0`;
   - an event has `event_time > received_at`;
   - a `"fill"` or `"replace"` event has `qty <= 0`;
   - a `"fill"` or `"replace"` event has `price_tick <= 0` while `leg == "outright"`;
   - a `"new"`, `"ack"`, `"cancel"` or `"reject"` event has `qty != 0`;
   - a `"new"`, `"ack"`, `"cancel"` or `"reject"` event has `price_tick != 0`;
   - the same `seq` appears among visible records with two records whose `kind`, `qty`, `price_tick` or `event_time` differ. Identical visible repeats (even with different `received_at`) are valid input and are deduplicated later.
2. **Unknown leg.** If `leg` is a string but neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`, reason `"unknown_leg"`, zero-result dict.

[OWNER] `limit_tick` (initial or replacement) is recorded in the lifecycle and accounting only; it is not enforced against fill or replace prices, so a fill may trade at any valid price for the leg even when it is above the initial limit on a buy or below it on a sell.
3. **Audit cutoff (causality).** A record is visible when `received_at <= as_of` (equality is visible). Records with `received_at > as_of` were not observed at the audit cutoff and must not influence any reconstruction field, conflict validation or status; they are counted in `future_count` as the number of input records with `received_at > as_of` (including repeats, before deduplication). Events are never excluded for age otherwise: an old visible execution report is applied.
4. **Duplicates.** Among visible records, collapse identical repeats of the same `seq`. `duplicate_count` is the number of visible records minus the number of distinct visible `seq` values. A duplicated `"fill"` is one execution, never two.
5. **Venue ordering.** Order the surviving visible records by ascending `seq`, regardless of their order in the input list and regardless of `received_at`. The reconstructed lifecycle is in venue sequence order.
6. **Lifecycle preamble.** With no visible records, or with the smallest visible `seq` not a `"new"` event, return status `"inconsistent"`, reason `"missing_new"`. Otherwise, if the sorted visible `seq` values are not consecutive integers (no gaps), return status `"inconsistent"`, reason `"gap"`. `missing_new` has precedence over `gap`; both have precedence over every transition rule below.
7. **State machine.** Start in state `"pending"`, with current total quantity equal to `quantity`, current limit equal to `limit_tick`, filled quantity `0`, and an empty canonical `lifecycle`. Process every ordered record:
   - If the state is terminal (`"filled"`, `"canceled"`, `"rejected"`), return `"inconsistent"` with reason `"after_terminal"` before examining the record's kind.
   - `"new"`: legal only in state `"pending"`, entering state `"new"`; otherwise return `"inconsistent"` / `"invalid_transition"`.
   - `"ack"`: legal only in state `"new"`, entering state `"working"`; otherwise `"invalid_transition"`.
   - `"fill"`: legal only in state `"working"`. Let remaining be current total minus filled so far. If `qty > remaining`, return `"inconsistent"` / `"overfill"` (equality is allowed and fills the order). That refusal is absolute and is the rule that prevents an unintended position reversal: a fill exceeding the remaining quantity would move the reconstructed position past what the order authorises and, when the position is near zero, across zero to the opposite sign (for example a sell order of quantity 5 against `position_before` 5 with 3 filled would, on a further fill of 3, go from position +2 to -1). `position_before` never relaxes the remaining-quantity check: such a fill is refused whether or not the position would change sign. Otherwise add `qty` to filled quantity, record the fill for accounting, and if filled quantity now equals current total, enter terminal state `"filled"`.
   - `"replace"`: legal only in state `"working"`. It is a cancel-replace of the unfilled remainder. Its `qty` is the new **total** order quantity and must satisfy `filled_qty < qty <= quantity` (strictly above filled, at most the original quantity; equality with original is allowed). Otherwise return `"inconsistent"` / `"invalid_replace"`. Set current total to `qty` and current limit to `price_tick`. State remains `"working"`.
   - `"cancel"`: legal only in state `"working"`, entering terminal state `"canceled"`; otherwise `"invalid_transition"`.
   - `"reject"`: legal only in states `"new"` or `"working"`, entering terminal state `"rejected"`; otherwise `"invalid_transition"`.
   Each processed record is appended to canonical `lifecycle` in the applied order as `[seq, kind, qty, price_tick]`, including fills, replaces, and the terminal event.
8. **Accounting on a successful reconstruction (status `"ok"`, reason `"ok"`).**
   - **Position reconciliation.** The position implied by the reconstruction is `position_before + filled_qty` for a `"buy"` order and `position_before - filled_qty` for a `"sell"` order. It must equal the authoritative `position_balance`; if it does not, return `"inconsistent"` / `"position_mismatch"` and the zero-result dict of rule 9. Reconciliation runs only after every transition succeeds, so a refused lifecycle reports its own reason (overfill, invalid_replace, gap and so on) first. Filled quantity and the remaining quantity must therefore reconcile with the authoritative position balance, not merely with the order's own local counters.
   - `filled_qty` is total filled contracts. `remaining_qty` is current total quantity minus `filled_qty` (zero when filled). `limit_tick` is the current limit after any replace. `final_state` is the final state after the last record (`"new"` or `"working"` if not terminal). `fill_count` is the number of applied fill records. `order_id` is the input `order_id`.
   - `net_cash_cents` is the signed cash flow from applied fills only: for each fill, `qty * price_tick * tick_cents` added for a `"sell"` order and subtracted for a `"buy"` order. Prices may be negative or zero on a spread, so the sign can cross zero; the sign is never dropped.
   - `fees_cents` is `fee_per_contract_cents * filled_qty`, charging each filled contract once after deduplication and after excluding future and duplicate records.
   - `average_fill_num` / `average_fill_den` encode the quantity-weighted average fill price in ticks as an exact reduced rational `num / den` with `den > 0`: `num = sum(qty * price_tick)` over applied fills, `den = filled_qty`, reduced by the greatest common divisor of `abs(num)` and `den`. A negative spread price may make `num` negative. With no fills return `0 / 1`.
   - `requires_review` is `1` when `filled_qty >= review_qty_threshold` and `0` otherwise. Equality is inclusive; threshold `0` therefore always yields `1` (including for zero filled quantity).
9. **Empty and early returns.** For statuses `"invalid"`, `"unknown_leg"`, and `"inconsistent"` return empty `lifecycle`, `final_state` `"none"`, and every integer field `0` (including `order_id`, `duplicate_count`, `future_count` and `requires_review`).
10. **Closed vocabularies.** `status` is one of `"invalid"`, `"unknown_leg"`, `"inconsistent"`, `"ok"`. `reason` is one of `"invalid"`, `"unknown_leg"`, `"missing_new"`, `"gap"`, `"after_terminal"`, `"invalid_transition"`, `"overfill"`, `"invalid_replace"`, `"position_mismatch"`, `"ok"`. `final_state` is one of `"none"`, `"pending"`, `"new"`, `"working"`, `"filled"`, `"canceled"`, `"rejected"` (`"pending"` is unreachable after a successful reconstruction because the first record must be `"new"`). The result must be independent of the order of `events` and replaying the same packet in a fresh call must return the same dict.

## Provenance

[OWNER] No evidence-register Q-row exists for Q85: the register's assignment table has rows for Q01–Q20 only, and no row is invented for Q85; reuse and gap are stated inline here. Reused directly: E10 Rithmic bridge (`/home/joe/repos/rithmic-nt8-bridge`, order lifecycle and reconnect/reconciliation evidence, 66 protocol vectors) supplies the lifecycle concern that order events must be reconstructed from a recorded stream rather than assumed; its actual wire message names, acknowledgement timing and sequence-field encoding are not reproduced and are outside the scored interface. E08 Bookmap exporter evidence (`/home/joe/Documents/bookmap-orderflow-exporter*`) establishes that execution records with order identifiers exist and can be replayed; no capture field or real format is asserted here. E02 `flow_engine.py` supplies the causal-clock discipline: records are ordered on the clock that produced them and reconstructed point-in-time from a recorded stream. E04 `aggregate.py` is a predeclared statistical screen: `n >= min-n` pooled independent events, events in at least 6 sessions, positive pooled excess and positive leave-one-session-out minimum at every stop, at least 70 % of sessions positive, keep at most 5, session-block bootstrap confidence intervals, Benjamini–Hochberg, and a `--i-have-frozen-the-definitions` gate before validation or holdout data is touched. E04 supports none of the event-accounting rule used here: that row does not establish that a defined universe is accounted for rather than silently dropped, and none of its screen fields defines duplicate collapse, audit-cutoff visibility, venue-sequence ordering or sequence-gap refusal. The accounting rule (every visible record is either applied, counted as a duplicate or counted as future, and a missing sequence number is refused explicitly) is therefore `[OWNER]`-defined in this task and is not attributed to E04; E04 is cited only as an unrelated example of a frozen-definition statistical screen outside the graded interface. E01/E05 Flow.42 and theory-of-operation material are not used as an oracle, and no commercial detector is claimed to implement this audit reconstruction. E03 `label_outcomes.py` is not cited as a source for any arithmetic here: it works in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`), has no integer-cent accounting and no calendar-spread handling. The integer-cent arithmetic, the 5000-cent point value and the 1250/250 tick split are `[OWNER]`/`[EXCHANGE]` rules of this task. No equivalence or superiority claim is made.

[OWNER] Added here and owned by this task rather than presented as market or vendor behaviour: the synthetic event-feed contract, the audit-cutoff visibility rule, duplicate collapse and duplicate/conflict accounting, venue-sequence ordering and gap refusal, the lifecycle state machine and its transition precedence, cancel-replace total-quantity semantics, the position-before / position-balance reconciliation and the overfill refusal that prevents an unintended position reversal, the signed cash and rational average-fill accounting, the review threshold, and the closed status/reason vocabularies. This is an audit reconstruction exercise, not an implementation of any Rithmic or venue protocol.

## Boundaries

[OWNER] All orders, events, sequence numbers, clocks, prices, fees, cutoffs and thresholds are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records are used. This audit task controls no orders or capital.
[EXCHANGE] ES point value 5000 cents, outright minimum tick 1250 cents and calendar-spread minimum tick 250 cents follow the CME ES contract specification recorded in BASELINE.md. Zero and negative prices being accepted on a calendar spread are stated as `[OWNER]` synthetic fixture semantics consistent with a spread that can trade there, not as an exchange rule about spread pricing. No exchange rule about event sequencing, cancel-replace or audit retention is asserted.
[VENDOR] The Rithmic bridge is cited only for the lifecycle and reconciliation concern (E10); its actual wire message semantics, acknowledgement timing and reconnect behaviour are unverified and outside the scored interface. Flow.42, TTW and Bookmap behaviour is not asserted or approximated. No equivalence or superiority claim is made.
[EMPIRICAL] No measured duplicate rate, drop rate, transit delay, fee schedule, fill rate or review threshold is supplied; `as_of`, `fee_per_contract_cents` and `review_qty_threshold` are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That raw order feeds can contain unordered, duplicated, delayed and conflicting records; that venue sequence order is authoritative over arrival order; that records received after the audit cutoff must not affect the reconstruction; and that a missing sequence number makes a lifecycle unreconstructable are unvalidated premises of this synthetic exercise. The task grades only faithful application of these stated rules, not the behaviour of any live venue or vendor system.
