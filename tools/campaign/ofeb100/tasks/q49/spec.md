# Q49 — Opening and closing auction imbalance projection

## Provenance

- [OWNER] There is no Q49 register row in EVIDENCE-REGISTER.md. The register's assignment table (EVIDENCE-REGISTER.md section 2) has rows for Q01–Q20 only; no register row is invented for Q49 and reuse and gap are stated inline here. The OFEB-100 assignment map, Stage 3 auction mechanics row, assigns Q49 the opening and closing projection. E01 (`FLOW42-MATRIX.md`, Auction Engine row), E02 (`flow_engine.py`), E05 (`THEORY_OF_OPERATION.md`) and E06 (Auction Engine summary) are context and design precedent only: none of them establishes a call-auction clearing or imbalance-projection rule, which is the gap this assignment fills.
- [OWNER] Q49 follows E02's session separation and point-in-time filtering (`evidence/flow_engine.py`, `Engine.on_second`, `profile_levels` and `on_mbo`). It applies those design patterns to synthetic auction snapshots through a standalone implementation.
- [VENDOR] E05 (`evidence/THEORY_OF_OPERATION.md`, pipeline steps 1–5) records a Flow42 last-trade profile with completed prior-session context and a state classifier. E01 (`evidence/FLOW42-MATRIX.md`, Auction Engine row) records partial coverage and marks the 17-state classifier as unbuilt in DR100. These artifacts serve as context for the difference between observed trade profiles and the book required by this projection.
- [OWNER] Q49 adds a deterministic, synthetic call-auction calculation using eligible market and limit lots, separated by session and auction phase. The point-in-time selector, staleness policy, price ladder and clearing tie-breaks are defined below by this assignment.

## Boundaries

- [EXCHANGE] Venue auction schedules, order eligibility, reference-price rules, collars and actual clearing algorithms are outside the scored interface.
- [VENDOR] Live imbalance messages, feed revision semantics and Flow42 classifier equivalence are outside the scored interface.
- [OWNER] Inputs are hypothetical snapshots of auction-eligible interest. Results are indicative at the supplied decision time. The task covers projection and abstention. It carries no execution, risk-control or trading authority and is classified as non-capital-critical.
- [EMPIRICAL] The fixtures are synthetic and require no market data or discovery or holdout markers. Forecast accuracy and trading performance are outside the scored interface.
- [HYPOTHESIS] Whether pre-auction imbalance predicts later fills or returns is outside the scored interface.

## Candidate contract

[OWNER] Answer with a single ` ```python ` fenced block containing a Python module defining `project(request)`. Return the stated dictionary. Use integer arithmetic and only the supplied input. The grader imports your module in an isolated subprocess and calls `project` twice in the same process for each case, sending the identical request both times. Both returned results are scored against the same expected result; no call is a warm-up and no result is discarded. Each call must therefore compute its answer from its argument alone, with no state carried from the first call to the second. The module must complete every call and return normally. Keep all computation in memory. Standard-library imports are limited to `__future__`, `bisect`, `collections`, `collections.abc`, `copy`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `math`, `operator` and `typing`. File, environment, network and process access are forbidden.

[OWNER] The request has these keys. Input dictionaries have exactly the documented fields. All numeric inputs are Python integers. Timestamps are on the same UTC nanosecond clock. Tick prices are signed offsets from a common fixture origin.

| Key | Value |
|---|---|
| `session_id` | Opaque, case-sensitive string identifying the requested session |
| `phase` | Exactly `open` or `close` |
| `decision_time_ns`, `auction_time_ns` | Nonnegative integers giving the decision and the scheduled call for that session and phase |
| `max_age_ns` | Nonnegative maximum age of a usable observation |
| `min_tick`, `max_tick` | Inclusive permitted clearing range with at most 2,001 integer ticks, known at the decision |
| `reference_half_ticks` | Price reference known at the decision, as an integer in half-ticks from the same origin. It lies between `2 * min_tick` and `2 * max_tick`, inclusive. |
| `snapshots` | List of observations in arbitrary order, potentially from other sessions and phases |

[OWNER] Each snapshot has `session_id` and `phase` with the meanings above, nonnegative `event_time_ns` and `recv_time_ns` with `event_time_ns <= recv_time_ns`, nonnegative integer `revision`, and `quality` equal to `complete` or `incomplete`. It also has nonnegative integer `market_buy_lots` and `market_sell_lots` and two lists `buys` and `sells`. Each list row is `[limit_tick, lots]` with signed integer `limit_tick` and positive integer `lots`. A limit may lie outside the permitted clearing range. Add all rows, including rows at the same price. Sizes and totals may exceed `2**53`. An incomplete observation has the same fields and may contain partial quantities. Within a session and phase, repeated `(event_time_ns, revision)` pairs carry identical quality and book contents and may have different receive times. Each snapshot is a full replacement of any earlier snapshot, including when it reports incomplete evidence. Gaps in revision numbers need no recovery because revisions are snapshots.

[OWNER] Apply the rules in this order. The ordering also defines precedence when multiple conditions hold.

1. If `decision_time_ns >= auction_time_ns`, return `auction_closed`.
2. Restrict the snapshots to the exact requested session and phase and to `recv_time_ns <= decision_time_ns`. With none, return `missing`. Of the remaining snapshots, choose the greatest `(event_time_ns, revision)` in lexicographic order. Receive time sets availability. The event time and revision set priority. Repeated copies of the selected version have the same result.
3. If `decision_time_ns - event_time_ns > max_age_ns` for the selected snapshot, return `stale`. The exact age limit is usable. If the selected snapshot's quality is `incomplete`, return `incomplete`. Older complete observations supply no quantities in either case.
4. For each integer tick `p` in the permitted range, compute demand as market buy lots plus buy rows with `limit_tick >= p`. Compute supply as market sell lots plus sell rows with `limit_tick <= p`. The matched lots are `min(demand, supply)`. The signed imbalance is `demand - supply`. Positive means excess buy interest, negative means excess sell interest, and zero means balanced interest at `p`.
5. Choose the tick by greatest matched lots, then smallest absolute signed imbalance, then smallest `abs(2 * p - reference_half_ticks)`, then lowest tick. All ticks in the range participate, including unquoted ticks. If the best match is zero, return `no_match`. Otherwise return `ok` with the selected price, matched lots and signed imbalance.

[OWNER] Return exactly these four keys. `status` is one of `auction_closed`, `missing`, `stale`, `incomplete`, `no_match` or `ok` as defined above. For `ok`, `price_tick`, `matched_lots` and `imbalance_lots` are Python integers with the values from rule 5. For every other status, all three fields are `None`. A known zero signed imbalance is the integer `0`. The output has no interval or distribution fields.

## Coverage and budget

- [OWNER] `as_of_visibility` covers receive-time eligibility and event-time/revision priority.
- [OWNER] `auction_isolation` covers exact session and phase selection.
- [OWNER] `abstain_on_insufficient_book` covers the call-time cutoff, missing/stale/incomplete evidence and zero executable lots.
- [OWNER] `deterministic_clearing` covers integer-exact, inclusive-ladder matching and every tie-break.
- [OWNER] The answer budget is 8,192 tokens. The grader timeout is 300 seconds. The supplied fixtures and their derived cases use only the specified input schema.
