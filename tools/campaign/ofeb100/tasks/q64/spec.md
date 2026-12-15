# Q64 — Basis and calendar-spread arbitrage boundaries

[HYPOTHESIS] An ES calendar spread quoted against two outright ES legs can show an apparent edge, but only a fresh, symbol-matched set of legs on the correct tick regimes defines a real boundary. A stale or mismatched leg must never be promoted to an opportunity merely because its arithmetic looks favourable.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `assess(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `assess` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered. Quote IDs are positive and unique. Times are seconds on the exchange clock.

- `reference` is a dict with string symbols `near`, `far` and `spread` naming the expected instruments for the three required roles.
- `now` is the current exchange-clock time in seconds.
- `max_age` is the largest admissible age of a market observation in seconds, non-negative.
- `threshold_cents` is the required net edge in integer cents, non-negative.
- `cost_cents` is the round-trip execution cost per spread unit in integer cents, non-negative, charged once against each direction candidate.
- `quotes` is a list of `[id, role, symbol, bid, ask, ts]`. `role` is `"near"`, `"far"` or `"spread"`. `symbol` is the instrument the source stamped on the quote. `bid` and `ask` are integer ticks on the tick regime of `role`; `bid <= ask` is required and prices may be negative because a calendar spread can be negative. `ts` is the observation time in seconds.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. The `near` and `far` outright quotes are in outright ticks (1250 cents each); the `spread` quote is in calendar-spread ticks (250 cents each). The two tick regimes must not be conflated.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "direction": string or null, "edge_cents": int}`. For each early return `direction` is `null` and `edge_cents` is 0.

1. If `max_age < 0`, `threshold_cents < 0` or `cost_cents < 0`, or `reference` lacks a non-empty string for any of `near`, `far`, `spread`, return `"invalid"`.
2. Validate every quote: if any quote has `id <= 0`, a repeated `id`, a `role` outside `near`/`far`/`spread`, `bid > ask`, or `ts > now`, return `"invalid"`.
3. If any required role (`near`, `far`, `spread`) has no quote, return `"incomplete"`. If any required role has more than one quote, return `"ambiguous"`. `incomplete` has precedence over `ambiguous`.
4. The single quote selected for each role must have `symbol` equal to `reference[role]`. If any selected symbol differs, return `"leg_mismatch"`. A mismatched leg is never an opportunity, however favourable its arithmetic.
5. A selected quote is admissible when `now - ts <= max_age`; equality at `max_age` is admissible and one second older is stale. If any selected quote is stale, return `"stale"`. A stale leg is never an opportunity, however favourable its arithmetic.
6. Convert prices to integer cents: `near_bid = near.bid * 1250`, `near_ask = near.ask * 1250`, `far_bid = far.bid * 1250`, `far_ask = far.ask * 1250`, `spread_bid = spread.bid * 250`, `spread_ask = spread.ask * 250`. Compute the synthetic spread `synthetic_bid = near_bid - far_ask` and `synthetic_ask = near_ask - far_bid`.
7. Compute both candidate edges in cents: `edge_buy = synthetic_bid - spread_ask - cost_cents` (buy the market spread at its ask and sell the synthetic spread at its bid) and `edge_sell = spread_bid - synthetic_ask - cost_cents` (sell the market spread at its bid and buy the synthetic spread at its ask). Let `best` be the larger edge. On an exact tie `edge_buy == edge_sell`, the chosen direction is `"buy_spread"`.
8. If `best >= threshold_cents`, return status `"opportunity"`, the chosen direction (`"buy_spread"` or `"sell_spread"`), and `"edge_cents": best`. Equality at the threshold is an opportunity; `best = threshold_cents - 1` is not. Otherwise return status `"no_arb"`, `"direction": null`, and `"edge_cents": best`.

[OWNER] `status` takes only `"invalid"`, `"incomplete"`, `"ambiguous"`, `"leg_mismatch"`, `"stale"`, `"opportunity"`, `"no_arb"`. `direction` takes only `"buy_spread"`, `"sell_spread"` or `null`; it is non-null only when `status` is `"opportunity"`. Precedence among early returns is `invalid`, then `incomplete`, then `ambiguous`, then `leg_mismatch`, then `stale`. The result is independent of the order of `quotes`.

## Provenance

[OWNER] There is no Q64 register row in EVIDENCE-REGISTER.md. BASELINE.md records the CME ES contract specification for the point value and the two minimum-tick regimes, which Q64 reuses directly as `[EXCHANGE]` economics. E02 `flow_engine.py` supplies the causal point-in-time observation discipline reused here as the rule that a market quote is evaluated on exchange time and may be stale. E03 `label_outcomes.py` does not supply the integer-cent valuation convention: it uses float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) with no cents and no calendar-spread handling, so integer-cent arithmetic, the 5000-cent point value and the 1250/250 tick split are an `[OWNER]`/`[EXCHANGE]` requirement and not an E03 capability. E04 `aggregate.py` supplies the frozen-definitions discipline reused as the explicit threshold and precedence order. E01 `FLOW42-MATRIX.md` is cited only as evidence that no verified commercial basis or calendar-spread arbitrage component exists in our evidence; no vendor detector behaviour is claimed.

[OWNER] Added here are the synthetic three-quote contract, explicit role/symbol matching, definition of admissible age with equality accepted, exact integer-cent synthetic spread and edge arithmetic across both tick regimes, strict threshold equality semantics, tie precedence, validation precedence, and the rule that stale or mismatched legs are reported as non-opportunities. The exercise does not connect to a real quote feed, model queue position, latency, borrow or financing, margin, or actual execution, and does not estimate a market-observed basis distribution.

## Boundaries

[OWNER] All packets, quotes, symbols, clocks, thresholds and costs are synthetic. No real licensed market data, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick (0.25 points = 1250 cents) and calendar-spread minimum tick (0.05 points = 250 cents) follow the CME ES contract specification recorded in BASELINE.md. No exchange fee schedule, calendar-spread convention nuance beyond the stated synthetic formula, or execution priority rule is asserted.
[VENDOR] No commercial basis, spread or arbitrage detector behaviour is asserted; E01 is a principle reference only and no equivalence or superiority is claimed.
[EMPIRICAL] No measured basis, calendar-spread pricing distribution, stale-quote frequency or latency distribution is supplied.
[HYPOTHESIS] That a fresh, symbol-matched synthetic spread against a market spread quote defines an actionable arbitrage boundary under a stated integer cost, and that a stale or mismatched leg is not an opportunity, are synthetic premises of this exercise, not a claim about live market profitability.
