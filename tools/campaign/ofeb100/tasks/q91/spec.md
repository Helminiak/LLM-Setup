# Q91 — Distinguishing vendor correction from a new observation

[HYPOTHESIS] A vendor record stream can carry duplicates, amendments to an earlier record, and genuinely new observations. Treating a correction as a new observation double-counts the market; treating a new observation as a correction discards it. When the same record id appears with a changed payload and no revision marker, the stream cannot distinguish a correction from a second observation, and the correct answer is to report the pair as ambiguous rather than guess.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `assess(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `assess` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with the following keys. All numbers are integers. `records` may be listed in any order.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is invalid.
- `as_of` is the assessment time, `as_of >= 0`.
- `materiality_cents` is the non-negative integer threshold used by rule 7.
- `records` is a non-empty list of six-element records `[id, rev, side, qty, price_tick, observed_at]`:
  - `id` is a positive integer identifying the vendor record;
  - `rev` is either `null` (no revision marker) or a non-negative integer revision number (`0` for an original observation, higher numbers for later revisions);
  - `side` is `"buy"` or `"sell"`;
  - `qty` is a positive integer;
  - `price_tick` is an integer, in minimum-tick units. On an `outright` leg it must be strictly positive; on a `calendar_spread` leg it may be positive, zero or negative;
  - `observed_at` is an integer satisfying `0 <= observed_at <= as_of`.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. `tick_cents` is therefore `1250` on `"outright"` and `250` on `"calendar_spread"`. All money is exact integer cents and no value is rounded through a float.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "observation_count": int, "correction_count": int, "material_correction_count": int, "authoritative_flow_cents": int, "naive_flow_cents": int, "total_correction_delta_cents": int, "flow_sign": int}`.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"`, reason `"invalid"`, and every integer field 0. Every non-conforming input must return this dict and must not raise.
   - `packet` is not a dict;
   - `leg` is missing or is not `"outright"` or `"calendar_spread"`;
   - `as_of` is missing, is not an integer, or is `< 0`;
   - `materiality_cents` is missing, is not an integer, or is `< 0`;
   - `records` is missing, is not a list, or is empty;
   - a record is not a six-element list `[id, rev, side, qty, price_tick, observed_at]`;
   - `id` is not an integer or is `<= 0`;
   - `rev` is neither `null` nor an integer `>= 0`;
   - `side` is not `"buy"` or `"sell"`;
   - `qty` is not an integer or is `<= 0`;
   - `price_tick` is not an integer, or on an `outright` leg is `<= 0`;
   - `observed_at` is not an integer, is `< 0`, or is `> as_of`.
   In this contract `true` and `false` are not integers.

2. **Signed notional.** For one record payload `(side, qty, price_tick)` on a leg with the stated `tick_cents`, its signed notional is `(1 if side == "buy" else -1) * qty * price_tick * tick_cents`, in exact integer cents. `naive_flow_cents` is the sum of that signed notional over **every record row** in the input as if each row were an independent new observation; it is a defined naive baseline, not the answer. Because the formula multiplies by `price_tick`, on a `calendar_spread` leg a negative `price_tick` reverses the sign of the contribution (a `buy` at a negative price contributes a negative amount and a `sell` at a negative price contributes a positive amount), and `price_tick == 0` makes the signed notional exactly 0. Thus a quantity correction at `price_tick == 0` has correction delta 0. `authoritative_flow_cents` and `naive_flow_cents` are sums of this signed notional, not an economic order-flow direction.

3. **Grouping by record id.** Group records by `id`; records with different `id` values are always different observations, even when their payloads are identical. Within one `id`, a payload is `(side, qty, price_tick)`; `rev` and `observed_at` are metadata, not payload. If every row for an `id` has the same payload, that `id` is one observation (duplicate retransmissions of an unchanged payload are idempotent and are not corrections and not extra observations). Otherwise the `id` has changed payloads.

4. **Revision authority for a changed payload.** When an `id` has changed payloads and every row for that `id` carries an integer `rev`, the authoritative payload is the unique payload at the largest `rev` for that `id`. Earlier revisions are superseded and are not counted as separate observations. It is a **correction**: it adds exactly 1 to `observation_count` (once for the `id`), adds 1 to `correction_count`, and contributes only the authoritative payload's signed notional to `authoritative_flow_cents`. Its correction delta is the authoritative signed notional minus the signed notional of the payload at the smallest `rev` for that `id`; the sum of these deltas over all correcting ids is `total_correction_delta_cents`. `observation_count` is the total number of distinct `id` values in the input. Input list order never determines authority.

5. **Ambiguity is reported, never guessed.** For an `id` with changed payloads:
   - if **any** row for that `id` has `rev` equal to `null`, the pair is ambiguous for lack of a revision marker and must not be resolved by choosing a revision, a list position, or a payload;
   - else (all rows carry integer `rev`), if any revision value has more than one distinct payload for that `id` (including an earlier revision, not only the largest), the pair is ambiguous for conflicting payloads at the same revision;
   - if the packet contains any such ambiguous `id`, the whole packet returns status `"ambiguous"`, every integer field 0, and reason `"ambiguous_no_revision_marker"` if at least one `id` had a missing revision marker, otherwise reason `"ambiguous_conflicting_revision"`. The missing-marker reason takes precedence over the conflicting-revision reason even when both occur. A valid observation on another `id` is not partially reported.

6. **New observations are not collapsed.** Each distinct `id` contributes exactly one authoritative observation regardless of how many IDs share a payload; only corrections replace an earlier version of the **same** `id`. Duplicate rows of one `id` with an unchanged payload collapse to one authoritative observation, while distinct `id` values with identical payloads remain separate observations.

7. **Materiality threshold.** For each correction, let `delta` be its correction delta from rule 4. It is a material correction when `abs(delta) >= materiality_cents`; equality is material. `material_correction_count` counts only corrections satisfying this test, never new observations and never duplicate rows. A threshold of 0 makes every correction material even when its delta is 0.

8. **Flow sign and zero crossing.** `flow_sign` is `1` when `authoritative_flow_cents > 0`, `-1` when it is `< 0`, and `0` when it is exactly `0`. With the authoritative and naive flows computed, choose `reason` in this precedence:
   - `authoritative_flow_cents == 0` → `"zero_authoritative"`;
   - otherwise `naive_flow_cents == 0` → `"zero_naive"`;
   - otherwise the signs of `authoritative_flow_cents` and `naive_flow_cents` differ → `"sign_flipped"`;
   - otherwise → `"sign_preserved"`.

9. **Determinism and order.** The result must be independent of the order of `records` and of replaying the same packet in a fresh call. Lists may be unordered.

[OWNER] `status` takes only `"invalid"`, `"ambiguous"`, `"reconciled"`. `reason` takes only `"invalid"`, `"ambiguous_no_revision_marker"`, `"ambiguous_conflicting_revision"`, `"zero_authoritative"`, `"zero_naive"`, `"sign_flipped"`, `"sign_preserved"`.

## Provenance

[OWNER] No evidence-register Q-row exists for Q91: the register's assignment table has rows for Q01–Q20 only, and no row is invented for Q91; reuse and gap are stated inline here. Reused as motivation only: E08 Bookmap exporter evidence establishes that execution/market records exist in captured streams and must be reconciled rather than assumed one row per event; E10 Rithmic bridge (`/home/joe/repos/rithmic-nt8-bridge`) supplies the lifecycle and reconnect concern that a later message may amend an earlier one. Neither artifact's capture fields, wire framing, revision semantics or timing are asserted or reproduced here. No E03 claim is made: `label_outcomes.py` works in float ticks (`TICK = 0.25`, `COST = 1.0`), has no integer-cent accounting and no calendar-spread handling. Integer-cent arithmetic, the 5000-cent point value and the 1250/250 outright/spread tick split are `[OWNER]`/`[EXCHANGE]` campaign rules (BASELINE.md CME ES contract specification) and are never cited to E03. E01/E05 Flow.42 and theory-of-operation material are not an oracle: no commercial system is claimed to implement this reconciliation, and no equivalence or superiority claim is made.

[OWNER] Added here and owned by this task rather than presented as market or vendor behaviour: the synthetic packet contract, grouping by vendor record id, idempotent duplicate handling, the revision-authority rule with explicit `null` marker, the two ambiguity classes and their precedence, the integer-cent signed notional and naive baseline, the materiality threshold on absolute correction delta, the closed status/reason vocabularies, and the order-independence requirement. The exercise does not implement a live vendor feed, a database history store, or any real correction protocol.

## Boundaries

[OWNER] All packets, record ids, revisions, prices, quantities, activity times and thresholds are synthetic and remain inside the task directory. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records are used. This data-provenance exercise controls no orders or capital.
[EXCHANGE] ES point value 5000 cents, outright minimum tick 1250 cents and calendar-spread minimum tick 250 cents follow the CME ES contract specification recorded in BASELINE.md. Negative, zero and positive `price_tick` values on a calendar spread are stated `[OWNER]` synthetic fixture semantics consistent with a spread that can trade there, not an exchange rule about spread pricing.
[VENDOR] No vendor correction protocol, revision numbering scheme, wire format, tag or timing rule is asserted. E08 and E10 are cited only as motivation; their actual semantics are unverified and outside the scored interface. Flow.42, TTW, Bookmap and Rithmic behaviour is not asserted or approximated. No equivalence or superiority claim is made.
[EMPIRICAL] No measured duplicate rate, correction rate, materiality threshold or record distribution is supplied; `materiality_cents` is a per-packet input, not a calibrated constant.
[HYPOTHESIS] That vendor records can be duplicated, corrected and extended as described, that a changed payload without a revision marker is genuinely undecidable, that conflicting payloads at one revision are ambiguous, and that a naive every-row sum is a useful counterfactual are stated premises of this synthetic exercise; the task grades faithful application of these stated rules, not the behaviour of any live vendor system.
