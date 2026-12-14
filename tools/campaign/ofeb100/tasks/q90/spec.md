# Q90 — Slippage under a thin book

[HYPOTHESIS] Slippage under a thin book is only meaningful when the execution walks the actual resting depth: a single-level approximation understates cost or overstates fill availability, and an order that consumes more than the eligible book holds must be reported as depth-exhausted rather than silently clipped to what happened to be there.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `assess(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `assess` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with the following keys. All numbers are integers; booleans are not integers. Lists may be unordered.

- `instrument_kind` is exactly `"outright"` or `"spread"`. An outright ES tick is worth `1250` cents; a calendar-spread ES tick is worth `250` cents. This tick-value split is a campaign `[OWNER]`/`[EXCHANGE]` rule, not a float cost model.
- `side` is exactly `"buy"` or `"sell"`.
- `qty` is a positive integer number of lots.
- `limit_price_ticks` is an integer limit price in ticks. For an outright it must be `> 0`; for a spread any integer (negative and zero are permitted).
- `decision_price_ticks` is an integer benchmark price in ticks, the price at decision time. For an outright it must be `> 0`; for a spread any integer (negative and zero are permitted).
- `bids` and `asks` are non-empty lists of `[price_ticks, qty_lots]` levels, each a two-element list. Within each side prices are unique, level quantities are positive integers, and prices are integers obeying the same outright `> 0` / spread-any-integer rule. The best bid is the maximum bid price and the best ask is the minimum ask price; `best_bid < best_ask` is required (a crossed or locked book is invalid).

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "filled_qty": int, "unfilled_qty": int, "fill_ticks_total": int, "notional_cents": int, "levels_used": int, "slippage_cents": int, "tick_value_cents": int}`.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"`, reason `"invalid"`, and every integer field `0` (including `tick_value_cents`). Every non-conforming input must return this dict and must not raise.
   - the packet is not a dict;
   - `instrument_kind` is missing or not one of `"outright"`, `"spread"`;
   - `side` is missing or not one of `"buy"`, `"sell"`;
   - `qty` is missing, is not an integer, or is `<= 0`;
   - `limit_price_ticks` is missing, is not an integer, or (for `"outright"`) is `<= 0`;
   - `decision_price_ticks` is missing, is not an integer, or (for `"outright"`) is `<= 0`;
   - `bids` or `asks` is missing, is not a list, or is empty;
   - a level is not a two-element list `[price_ticks, qty_lots]`;
   - a level price is not an integer, or (for `"outright"`) is `<= 0`;
   - a level quantity is not an integer or is `<= 0`;
   - a price appears more than once within the same side;
   - the best bid is `>=` the best ask (crossed or locked book).

2. **Limit eligibility and side direction.** Let `tick_value_cents` be `1250` for `"outright"` and `250` for `"spread"` on every valid packet, including `"unfilled"` and `"depth_exhausted"` results.
   - **Buy:** if `best_ask > limit_price_ticks`, the order is not marketable: return status `"unfilled"`, reason `"limit_not_marketable"`, `filled_qty = 0`, `unfilled_qty = qty`, `tick_value_cents` set, all other numeric fields `0`. Otherwise the eligible levels are the ask levels with `price_ticks <= limit_price_ticks` (equality is eligible), ordered by ascending price.
   - **Sell:** if `best_bid < limit_price_ticks`, return `"unfilled"`, `"limit_not_marketable"` with the same fields as above. Otherwise the eligible levels are the bid levels with `price_ticks >= limit_price_ticks` (equality is eligible), ordered by descending price.
   Level lists are unordered in the input; ordering is by price, not by input position or input order of equal elements.

3. **Level-by-level walk and depth exhaustion.** Start with `remaining = qty`, `filled_qty = 0`, `levels_used = 0`, and the three accumulators `fill_ticks_total`, `notional_cents`, `slippage_cents` at zero. Walk eligible levels in order; for each, `take = min(remaining, level_qty_lots)`. If `take > 0`, add `take` to `filled_qty`, subtract `take` from `remaining`, increment `levels_used`, and add the level's contribution to the accumulators. Stop as soon as `remaining == 0`.
   - If `remaining == 0` after the walk: status `"filled"`, reason `"filled"`, `unfilled_qty = 0`.
   - If eligible levels are exhausted with `remaining > 0`: status `"depth_exhausted"`, reason `"depth_exhausted"`, `filled_qty` equal to what was actually consumed, `unfilled_qty = remaining` (= `qty - filled_qty`). A depth-exhausted order is reported as such with its unfilled remainder; it must never be relabelled `"filled"`, and the remainder must never be dropped or set to zero. Each level is consumed exactly up to its own quantity; taking the whole order at one price or clipping at the first level is not an exact walk.

4. **Integer accounting and signed slippage.** With `direction = +1` for a buy and `-1` for a sell, the accumulators over the levels actually used are exactly:
   - `fill_ticks_total = sum(price_ticks * take)`
   - `notional_cents = sum(price_ticks * take * tick_value_cents)`
   - `levels_used = count of levels with take > 0`
   - `slippage_cents = sum(direction * (price_ticks - decision_price_ticks) * take * tick_value_cents)`

   Slippage is total signed cents relative to `decision_price_ticks`: positive means execution was adverse (bought above or sold below the decision price), negative means favourable (bought below or sold above it), and `0` means the order filled exactly at the decision price in aggregate. All arithmetic is exact integer arithmetic; no rounding, float division or reduction is applied.

[OWNER] `status` takes only `"invalid"`, `"unfilled"`, `"depth_exhausted"`, `"filled"`. `reason` takes only `"invalid"`, `"limit_not_marketable"`, `"depth_exhausted"`, `"filled"`. Precedence is: invalid input first; then limit not marketable; then depth exhausted; then filled. The result must be independent of the order of level lists and of replaying the same packet in a fresh call.

## Provenance

[OWNER] No evidence-register Q-row exists for Q90: the register's assignment table has rows for Q01–Q20 only, and none is invented here; reuse and gap are stated inline. E08 Bookmap exporter evidence (MBO capture showing aggressor and passive order IDs and execution grouping) is the register's basis for the execution-realism domain and motivates the concern that resting depth, not merely touch, determines fills; no E08 capture data is reused as fixture material. E10 Rithmic bridge evidence establishes that queue position and latency are not measured in our capture, so this task does not model queue priority or latency and instead grades exact walking of a stated synthetic book. E03 `label_outcomes.py` is cited only as a behavioural reference for the cost-model domain; E03 works in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`), has no integer-cent accounting and no calendar-spread handling. Integer-cent arithmetic, the 5000-cent point value and the 1250/250 outright/spread tick-value split are `[OWNER]`/`[EXCHANGE]` campaign rules and are never cited to E03 or claimed as an E03 capability. E01/E05 Flow.42 and theory-of-operation material are not an oracle: no commercial detector or vendor fill model is claimed to implement this walk, and no equivalence or superiority claim is made.

[OWNER] Added here and owned by this task rather than presented as market or vendor behaviour: the synthetic book packet contract, the strict positive/negative price domains, duplicate and crossed-book invalid rules, the level-order walk with limit eligibility, the `depth_exhausted` outcome with its unfilled remainder, the signed decision-price slippage accumulator, the integer tick-value split, and the closed status/reason vocabularies. The exercise does not model queue position, hidden liquidity, latency, partial fills across a moving book, or a live execution simulator.

## Boundaries

[OWNER] All packets, books, level sets, instruments, decisions and outcomes are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records are used. This execution-realism exercise controls no orders or capital and consumes no holdout markers.
[EXCHANGE] ES contract economics referenced are the `[EXCHANGE]` published values: one tick outright is 0.25 index points = $12.50 = 1250 cents and one calendar-spread tick is 0.05 points = $2.50 = 250 cents; one point = $50 = 5000 cents. These are campaign arithmetic constants applied to integer tick prices in this synthetic contract, not a claim about wire protocol or fill behaviour.
[VENDOR] Flow.42, TTW, Bookmap and Rithmic wire, fill, queue or latency behaviour is not asserted or approximated. No equivalence or superiority claim is made.
[EMPIRICAL] No measured depth distribution, slippage rate, spread width, fill probability or level count is supplied; every book and order is a per-packet input, not a calibrated constant.
[HYPOTHESIS] That a thin book's cost is determined by walking resting depth level by level, that a single-level approximation is inadequate, and that a signed benchmark against a decision price captures execution slippage are stated premises of this synthetic exercise; the task grades faithful application of these stated rules, not the predictive value of any slippage model.
