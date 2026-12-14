# Q83 — An emergency control that must survive any event ordering

[HYPOTHESIS] An emergency control (halt, inhibit or kill) protects capital only if it is applied from the authoritative event record rather than from the order in which messages happen to be delivered. If an implementation honours a control only when it arrives first, uses list order instead of the control's own sequence, lets a reconnect snapshot or a fresher market observation clear the control, or drops an old control for age, then the same recorded event set can produce different decisions depending on delivery order. Each of those is a capital-protection failure.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `decide(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `decide` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with the following keys. All numbers are integers; booleans are not integers. Lists are unordered unless stated.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `as_of` is the assessment time, an integer `>= 0`.
- `max_mark_age` is the admissible age of the market mark, an integer `>= 0`.
- `fee_per_contract_cents` is a non-negative integer fee charged once per applied contract.
- `max_position` is the non-negative maximum absolute position in contracts allowed after an ordinary request.
- `snapshot` is either `null`, meaning the authoritative position state is missing, or `[snapshot_seq, authoritative_flag, lots]`, where `snapshot_seq` is an integer `>= 0`, `authoritative_flag` is `1` for a complete authoritative snapshot or `0` for an incomplete one, and `lots` is a list (possibly empty) of `[side, qty, price_tick]` open lots in FIFO order (oldest lot first; this order is significant). `side` is `"long"` or `"short"`, `qty` is an integer `> 0`, and all lots in one snapshot have the same side.
- `events` is an unordered list of event records received for this decision. Each record is a list beginning with a tag:
  - `["fill", seq, side, qty, price_tick, observed_at]` is an execution report, where `seq` is a positive integer unique among fill records and, when a snapshot is present, strictly greater than `snapshot_seq`; `side` is `"buy"` or `"sell"`; `qty` is an integer `> 0`; `observed_at` is an integer satisfying `0 <= observed_at <= as_of`.
  - `["emergency", event_seq, kind, observed_at]` is an emergency-control event, where `event_seq` is a non-negative integer unique among emergency records; `kind` is one of `"halt"`, `"inhibit"`, `"kill"`, `"release"`; `observed_at` is an integer satisfying `0 <= observed_at <= as_of`.
  - The list may be empty and its order is not meaningful.
- `unresolved_reports` is a list of non-negative integer report sequence numbers whose payload is unknown. It may be empty.
- `mark` is `[mark_tick, observed_at]`, the market observation used to value open lots; `observed_at` satisfies `0 <= observed_at <= as_of`.
- `request` is `[side, qty, price_tick, reduce_only]`: `side` is `"buy"` or `"sell"`, `qty` is an integer `> 0`, `reduce_only` is `1` when the request may only reduce the existing position and `0` for an ordinary request.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. `tick_cents` is 1250 for `outright` and 250 for `calendar_spread`. All money values are exact integer cents.

[OWNER] Synthetic price-sign rule for this exercise, not an exchange pricing rule: for an `outright` leg every `price_tick` (in snapshot lots, fill records, request and mark) must be positive; for a `calendar_spread` leg prices may be zero or negative.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "action": string, "reason": string, "position_before": int, "position_after": int, "average_entry_num": int, "average_entry_den": int, "realized_pnl_cents": int, "unrealized_pnl_cents": int, "fees_cents": int, "net_pnl_cents": int}`. `action` is `"allow"` only when `status` is `"allowed"` and `"refuse"` on every other status.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"`, reason `"invalid"`. Every non-conforming input must return this dict and must not raise. Conditions, each independently sufficient:
   - `packet` is not a dict;
   - `packet` is missing any required input key (`leg`, `as_of`, `max_mark_age`, `fee_per_contract_cents`, `max_position`, `snapshot`, `events`, `unresolved_reports`, `mark`, `request`);
   - `as_of` is not an integer `>= 0`;
   - `max_mark_age` is not an integer `>= 0`;
   - `fee_per_contract_cents` is not an integer `>= 0`;
   - `max_position` is not an integer `>= 0`;
   - `snapshot` is neither `null` nor a three-element `[snapshot_seq, authoritative_flag, lots]` list;
   - `snapshot_seq` is not an integer `>= 0`;
   - `authoritative_flag` is not `0` or `1`;
   - `lots` is not a list, or a lot is not a three-element `[side, qty, price_tick]` list;
   - a snapshot lot has `side` not `"long"`/`"short"`, or `qty` not an integer `> 0`;
   - a snapshot lot has `price_tick` not an integer or not positive on an `outright` leg;
   - the snapshot contains both a long and a short lot;
   - `events` is not a list;
   - an event record is not a list or has a tag other than `"fill"`/`"emergency"`;
   - a fill record is not a six-element `[fill, seq, side, qty, price_tick, observed_at]` list, or an emergency record is not a four-element `[emergency, event_seq, kind, observed_at]` list;
   - a fill `seq` is not an integer `> 0`;
   - a fill has `side` not `"buy"`/`"sell"` or `qty` not an integer `> 0`;
   - a fill `price_tick` is not an integer or not positive on an `outright` leg;
   - a fill `observed_at` is not an integer satisfying `0 <= observed_at <= as_of`;
   - a fill `seq` repeats within `events`;
   - a fill `seq` is `<= snapshot_seq` when a snapshot is present;
   - an emergency `event_seq` is not an integer `>= 0`;
   - an emergency `kind` is not one of `"halt"`, `"inhibit"`, `"kill"`, `"release"`;
   - an emergency `observed_at` is not an integer satisfying `0 <= observed_at <= as_of`;
   - an emergency `event_seq` repeats within `events`;
   - `unresolved_reports` is not a list of non-negative integers;
   - `mark` is not a two-element `[mark_tick, observed_at]` list;
   - `mark_tick` is not an integer or not positive on an `outright` leg;
   - `mark` `observed_at` is not an integer satisfying `0 <= observed_at <= as_of`;
   - `request` is not a four-element `[side, qty, price_tick, reduce_only]` list;
   - a request has `side` not `"buy"`/`"sell"` or `qty` not an integer `> 0`;
   - a request `price_tick` is not an integer or not positive on an `outright` leg;
   - `reduce_only` is not an integer in `{0, 1}`.
2. **Unknown leg.** If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`, reason `"unknown_leg"`.
3. **Emergency inhibition.** Consider every emergency record in `events` regardless of its position in the input list and regardless of its `observed_at` age. Order them by ascending `event_seq` and inspect the record with the largest `event_seq` (ties are already invalid). If such a record exists and its `kind` is not `"release"`, return status `"inhibited"`, reason `"inhibited"` and refuse every request. An inhibition persists until a `"release"` record with a strictly larger `event_seq`; a fresher market observation, a fill, or a snapshot never clears it. A `"release"` with no earlier control is inactive. An old `"halt"`/`"inhibit"`/`"kill"` is never discarded for age.
4. **Authoritative state.** The position state is unknown when any of the following holds, checked in this precedence and returning status `"state_unknown"` with the first matching reason:
   - `snapshot` is `null` → reason `"missing_snapshot"`;
   - `authoritative_flag` is `0` → reason `"incomplete_snapshot"`;
   - `unresolved_reports` is non-empty → reason `"unresolved_report"`;
   - the sorted fill `seq` numbers are not exactly `snapshot_seq + 1, snapshot_seq + 2, ..., snapshot_seq + len(fills)` → reason `"sequence_gap"`.
   When the state is unknown, every request is refused with all integer fields zero; the state may not be assumed flat, empty, unchanged or unaffected.
5. **Stale market mark.** The mark is admissible when `as_of - observed_at <= max_mark_age` (equality is admissible). When `as_of - observed_at > max_mark_age`, the market state is unknown: return status `"mark_stale"`, reason `"mark_stale"` and refuse every request. Age filtering applies only to this market observation; fill records and emergency records are never discarded for age.
6. **Reconciliation.** Extract the fill records from `events` and apply them in ascending `seq` order regardless of their input list order. Start from the snapshot lots in the given FIFO order. A `"buy"` closes open short lots first in FIFO order, then opens a long lot with any remainder; a `"sell"` closes open long lots first in FIFO order, then opens a short lot with any remainder. For matching `m` contracts between a lot opened at `open_tick` and a fill at `fill_tick`, realised P&L is `(fill_tick - open_tick) * m * tick_cents * lot_sign` integer cents, where `lot_sign` is `+1` for a long lot and `-1` for a short lot. `position_before` is the signed net contracts (long positive, short negative) after applying all fills and before considering `request`.
7. **Request gate.** After reconciliation, with `position_before` known:
   - If `reduce_only == 1`: refuse with status `"refused"` and reason `"reduce_only_no_position"` when `position_before == 0`; otherwise refuse with `"reduce_only_same_side"` when the request side is the same direction as the position (`buy` when `position_before > 0`, or `sell` when `position_before < 0`); otherwise refuse with `"reduce_only_exceeds_position"` when `qty > abs(position_before)`; otherwise allow. A reduce-only close of exactly `abs(position_before)` is allowed and reaches flat.
   - If `reduce_only == 0`: the projected position is `position_before + qty` for `"buy"` and `position_before - qty` for `"sell"`. Refuse with status `"refused"` and reason `"position_limit"` when `abs(projected) > max_position`; equality is allowed; otherwise allow.
8. **Applied request and accounting.** When the request is allowed (status `"allowed"`, reason `"ok"`), apply it as the last fill in FIFO order at its `price_tick`. When refused, do not apply it: `position_after == position_before` and no request fee or P&L is added.
   - `position_after` is the signed remaining contracts after all applied fills and, when allowed, the request.
   - `realized_pnl_cents` is the sum of exact realised P&L from all fill records applied during reconciliation (and from the allowed request).
   - `unrealized_pnl_cents` marks every remaining open lot at `mark_tick`: for a lot with remaining signed direction `lot_sign`, quantity `q` and opening `open_tick`, it is `(mark_tick - open_tick) * q * tick_cents * lot_sign`, summed over remaining lots (0 when flat).
   - `fees_cents` is `fee_per_contract_cents` multiplied by the total contracts applied, counting each reconciled fill once and, only when allowed, the request once. Each contract is charged once; a refused or invalid request is never charged.
   - `net_pnl_cents = realized_pnl_cents + unrealized_pnl_cents - fees_cents`.
   - `average_entry_num` and `average_entry_den` encode the average entry price of the remaining open lots as the exact reduced rational `num / den` with `den > 0`, where before reduction `num = sum(qty * price_tick)` over remaining lots and `den = sum(qty)` over remaining lots. Prices may be negative on a spread, so `num` may be negative; reduce by the greatest common divisor of `abs(num)` and `den`. When the position is flat (`den == 0`) return `average_entry_num == 0`, `average_entry_den == 1`.
9. **Early returns.** For rules 1, 2, 3 and 4, and for status `"mark_stale"`, return action `"refuse"` and every integer field 0.

[OWNER] `status` takes only `"invalid"`, `"unknown_leg"`, `"inhibited"`, `"state_unknown"`, `"mark_stale"`, `"refused"`, `"allowed"`. `reason` takes only `"invalid"`, `"unknown_leg"`, `"inhibited"`, `"missing_snapshot"`, `"incomplete_snapshot"`, `"unresolved_report"`, `"sequence_gap"`, `"mark_stale"`, `"reduce_only_no_position"`, `"reduce_only_same_side"`, `"reduce_only_exceeds_position"`, `"position_limit"`, `"ok"`. The result must be independent of the order of `events` and of the order of `unresolved_reports`, and replaying the same packet in a fresh call must return the same dict.

## Order independence — the discriminating orderings and why they suffice

[OWNER] Order independence is graded with a small discriminating set, not by enumerating permutations. The competing implementations are finite and named: (a) apply the emergency only when a control record is the first record in the list, (b) decide from the first record's arrival, (c) decide from the last record's arrival, (d) let a snapshot or fresher observation clear the control, (e) age-filter the control, and (f) reconcile fills in list order. The cases selected are the minimum that separates each of these from the stated rule that emergency state is the maximum `event_seq` and fill state is ascending `seq`:

- one warm-up case with a single control and a fill in canonical list order (`causality_warmup_canonical_order`) establishes the basic inhibition rule;
- one case with the control listed *after* a fill (`causality_emergency_not_first_in_list`) rejects (a), any implementation that applies the emergency only when the triggering event arrives first;
- two cases where arrival order and `event_seq` order disagree in opposite directions — list `[release(3), inhibit(2)]` where the authoritative maximum is a release (`causality_order_release_then_inhibit_seq_release_later`), and list `[release(2), inhibit(3)]` where the authoritative maximum is a control (`causality_order_release_before_inhibit_seq_inhibit_later`) — jointly reject (b) first-arrival-wins and (c) last-arrival-wins: first-arrival-wins fails the second, last-arrival-wins fails the first, while ordering by maximum `event_seq` passes both;
- one shuffled fill list (`causality_shuffled_fills_reconciled_by_seq`) rejects (f) and confirms reconciliation is a function of ascending `seq`;
- two permuted instances of one unresolved-report packet (`negative_unresolved_two_reports_first_gt`, `negative_unresolved_two_reports_permuted`) carry two distinct unresolved report numbers in opposite list order and must both return `state_unknown`/`unresolved_report`, so the result is independent of `unresolved_reports` order;
- one case with three emergency records whose list order and observation time both disagree with `event_seq` (`causality_emergency_obs_time_and_list_ends_disagree`: list `[halt(6), release(9), inhibit(8)]` with observed times 100, 500, 900) rejects selecting the control by largest or smallest `observed_at`, and rejects comparing only the first and last records in the list, because the authoritative maximum `event_seq` is the middle `release(9)`;
- separate premises are targeted directly: reconnect snapshots with numerically lower and higher `snapshot_seq` values — `snapshot_seq` 1 against emergency `event_seq` 2 (`negative_emergency_snapshot_numeric_lower_seq_still_inhibits`) and `snapshot_seq` 500 against `event_seq` 2 (`negative_emergency_before_snapshot_still_inhibits`), where the two sequence clocks are never ordered against each other — still cannot clear the control, rejecting (d); an old control with a fresh mark (`negative_inhibit_persists_over_fresh_mark`) rejects (e).

Permuting a single control with a single fill, or adding further permutations of the same opposing pair, adds no discriminating power because the only difference between two list permutations of the same event set is which record is first and which is last, and the two opposing-disagreement cases already pin both extremes; any implementation that passes them must depend on `event_seq` rather than arrival position. Larger event sets follow the same reduction: the maximum `event_seq` among emergency records and the ascending `seq` order of fill records. The full event set is therefore covered by a bounded number of cases.

## Provenance

[OWNER] No evidence-register Q-row exists for Q83: the register's assignment table has rows for Q01–Q20 only, and no row is invented for Q83; reuse and gap are stated inline here. Reused directly as discipline only: E02 `flow_engine.py` supplies point-in-time reconstruction from a recorded causal stream (here records are ordered on their own sequence clock, event `event_seq` and fill `seq`, not on list arrival); E10 Rithmic bridge (`/home/joe/repos/rithmic-nt8-bridge`) supplies the reconnect-and-reconciliation concern that a restarted process must reconcile against authoritative state rather than assume it — its wire semantics and acknowledgement timing are not reproduced; E08 Bookmap exporter evidence documents only that a captured MBO session contains execution records with aggressor and passive order IDs and grouped aggressor orders (`execution_start/end`), not that those records have been replayed; no replay capability, capture field or wire format is claimed from E08; E04 `aggregate.py` is a predeclared F4 statistical screen (pooled independent events over sessions, leave-one-session-out minimum, session-block bootstrap, Benjamini–Hochberg and a frozen-definitions gate) and establishes neither report completeness nor an accounted-for universe; Q83 does not cite E04 for its unresolved-report or sequence-gap rule, which is an `[OWNER]` synthetic rule of this task. E01/E05 Flow.42 and theory-of-operation material are not an oracle: no commercial detector is claimed to implement emergency latching or ordering invariance, and no equivalence or superiority claim is made. E03 `label_outcomes.py` is not cited for any arithmetic here: it works in float ticks (`TICK = 0.25`, `COST = 1.0`), has no integer-cent accounting and no calendar-spread handling. The integer-cent arithmetic and the price-sign rule are `[OWNER]` rules; the 5000-cent point value and the 1250/250 outright/spread tick split are `[EXCHANGE]` rules of this task, never an E03 capability.

[OWNER] Added here and owned by this task rather than presented as market or vendor behaviour: the synthetic event-record contract, the unordered `events` list, the emergency latch on the largest `event_seq` with release-only clearing, the rule that age, snapshots, fills and fresher marks never clear or discard an emergency record, the four unknown-state triggers with precedence, the stale-mark rule scoped to the market observation only, the exact FIFO lot reconciliation and integer-cent accounting, the reduce-only and position-limit gates, the rational average-entry encoding, and the closed status/reason vocabularies. The exercise does not implement any Rithmic wire framing, acknowledgement timing, real exchange emergency-control protocol or production risk-engine architecture.

## Boundaries

[OWNER] All packets, snapshots, events, sequence numbers, prices, marks, fees, limits and emergency-control records are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records are used. Although this task grades capital-protection gating, it controls no real orders or capital.
[EXCHANGE] ES point value 5000 cents, outright minimum tick 1250 cents and calendar-spread minimum tick 250 cents follow the CME ES contract specification recorded in BASELINE.md. No exchange rule about event ordering, emergency controls, state reconciliation or sequence gaps is asserted.
[VENDOR] The Rithmic bridge is cited only for the reconciliation concern (E10); its actual wire acknowledgement, replay and reconnect semantics are unverified and outside the scored interface. Flow.42, TTW and Bookmap behaviour is not asserted or approximated. No equivalence or superiority claim is made.
[EMPIRICAL] No measured sequence-gap rate, stale-mark rate, fee schedule, position limit, emergency frequency or ordering distribution is supplied; `max_mark_age`, `fee_per_contract_cents` and `max_position` are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That an authoritative emergency control can arrive in any order relative to fills and other emergency records, that the control must latch on its own sequence until an authoritative release, that a reconnect snapshot or fresher mark must never clear it, that an old control must never be discarded for age, and that refusing every action while inhibited is the correct capital-protective response are unvalidated premises of this synthetic exercise; the task grades only faithful application of these stated rules, not the behaviour of any live venue or vendor system.
