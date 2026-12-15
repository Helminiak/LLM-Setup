# Q44 — Which flow continues and which reverses

[HYPOTHESIS] A desk labels order flow into two classes, `absorbed` and `impulse`. For each class, decide whether forward displacement continues beyond the burst direction or reverses beyond its matched session baseline using one named discriminating statistic — the signed continuation share — and abstain when the ledger cannot discriminate.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `discriminate(packet)`. Use integer arithmetic only, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader compares both calls on fresh copies of each input in one process and grades the second return.

[OWNER] Input is a dict with keys `bursts` and `baselines`. All numbers are integers. Lists may be unordered. IDs and session numbers are positive. Values of `cls` are exactly `"absorbed"` and `"impulse"`; values of `book` are exactly `"outright"` and `"calendar"`; `direction` is -1 or 1. Input records follow these schemas, so malformed records are outside scope.

- `bursts` rows are `[id, session, cls, direction, contracts, book, signal_time, known_time, response_ticks]`. IDs are globally unique. `contracts` is positive. `signal_time` is when the burst was signalled and `known_time` is when its features were available, both integer seconds on one clock. `response_ticks` is the signed mid-price change over the fixed owner horizon after the signal, in the book's own ticks; a positive value is an upward move.
- `baselines` rows are `[session, direction, book, baseline_ticks]`, the expected response in the burst's direction, in ticks, for that session, direction and book. Each `(session, direction, book)` occurs at most once. Ignore keys that no burst requires. `baseline_ticks` is an integer count in that book's own tick unit (`outright` 0.25 index points, `calendar` 0.05 index points); a baseline row matches only bursts with the same session, direction and book.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "classes": list}`. On every early return `classes` is the empty list.

1. If any burst has `known_time > signal_time`, return `"lookahead"` before consulting baselines. Equality is legal.
2. If any burst's `(session, direction, book)` has no baseline row, return `"missing"`. Never impute or discard an unmatched burst.
3. If either named class has fewer than 30 bursts, or covers fewer than 6 distinct sessions, return `"thin"`. A class absent from `bursts` has zero of each. Both classes are tested.
4. Otherwise for each class, in ascending class-name order (`"absorbed"` then `"impulse"`), and for each burst of that class, with `d = direction`, `baseline_ticks` from the burst's `(session, direction, book)` baseline row, `e = d * response_ticks - baseline_ticks`, `tick_cents = 1250` for `"outright"` and `250` for `"calendar"`, and `weight = contracts * tick_cents`:
   - let `T` be the sum of `weight` over all bursts of the class, `U` the sum over bursts with `e > 0`, and `D` the sum over bursts with `e < 0`;
   - the named discriminating statistic is the **signed continuation share**, `SCS = 100 * (U - D) / T` truncated toward zero, that is `sign(numerator) * (abs(numerator) // denominator)` with `T > 0`;
   - the class verdict is `"cont"` if `SCS >= 30`, `"rev"` if `SCS <= -30`, and `"indistinct"` otherwise.
5. Return `"discriminated"` when the two verdicts are one `"cont"` and one `"rev"`, and `"indistinct"` otherwise (both decisive with the same verdict, or either verdict `"indistinct"`).

[OWNER] Each class row is a dict with exactly these keys:

- `class`: the class name string.
- `n`: number of bursts in the class.
- `sessions`: number of distinct sessions in the class.
- `excess_ticks`: sum of `e` over the class's bursts, one term per burst, unweighted by contracts. Each term is in its own burst's book tick unit, so a class mixing `outright` and `calendar` bursts sums unnormalised per-burst tick excesses; `excess_ticks` is not a common-unit quantity (use `excess_cents` for the common integer-cent sum).
- `excess_cents`: sum of `contracts * e * tick_cents` over the class's bursts, integer cents.
- `up_cents`: `U`. `down_cents`: `D`.
- `stat`: the `SCS` integer percent in `[-100, 100]`.
- `verdict`: `"cont"`, `"rev"` or `"indistinct"`.

[OWNER] These are the only outputs. Status strings are `"lookahead"`, `"missing"`, `"thin"`, `"discriminated"` and `"indistinct"`, under the precedence of rules 1 to 3 before 5. There are no interval or distribution outputs.

## Provenance

- [OWNER] Q44 register entry — E02 (`flow_engine.py`, `on_trade`, `_agg_complete`, `on_second`) supplies causal aggressor grouping, the point-in-time mid-price and near-touch depth distinctions. Reuse the concept of an aggressor group and a forward price response measured after the signal; nothing is re-derived from tick prints.
- [OWNER] E03 (`label_outcomes.py`, `outcome`, `base[(S,d)]`) separates an event from its forward price response and matches each event to a direction- and session-specific baseline. Reuse the matched-baseline idea; here baselines are supplied as fixture rows and no simulated entry, stop or cost is used.
- [VENDOR] E01 (`FLOW42-MATRIX.md`, AbsorptionMap and VolDynamics rows, both PARTIAL) and E05 (`THEORY_OF_OPERATION.md`) separate absorbed from impulse flow as a behavioural reference only. No detector trace, threshold or output enters the score, and no equivalence to Flow42 behaviour is claimed.
- [OWNER] Added here: the named signed continuation share, the weighting by exchange tick value in integer cents, the exact threshold of 30 percentage points, the precedence order, and the abstention rules (`thin`, `indistinct`). Nothing here regenerates Flow42 output, fits a model, or ranks a shortlist.

## Boundaries

- [EXCHANGE] ES contract unit is 5,000 cents per index point per contract; the outright minimum price fluctuation is 0.25 index points (1,250 cents) and the calendar-spread minimum is 0.05 index points (250 cents), per CME Group's ES contract specification as recorded in `BASELINE.md`. No fees, settlement or sizing are modelled.
- [VENDOR] No vendor behaviour is asserted. `absorbed` and `impulse` are fixture labels defined by the owner, not Flow42, TTW or Rithmic categories; vendor wire formats, detector semantics and lifecycle behaviour are outside the scored interface.
- [OWNER] All records, clocks, baseline rows, class labels, sample floors (30 bursts, 6 sessions), threshold (±30 SCS) and the response horizon are synthetic definitions of this offline diagnostic. Order admission, position and P&L accounting, order lifecycle, cancel/reconnect state and emergency controls are outside the API.
- [EMPIRICAL] Fixtures are synthetic; no licensed market data, no capture and no absorption marker (discovery or holdout) is used. No measured market performance is supplied.
- [HYPOTHESIS] Whether absorbed or impulse flow predicts continuation or reversal in ES is a hypothesis, not a graded truth. A `"cont"` or `"rev"` verdict describes only the supplied ledger's measured displacement against the supplied baseline; it does not establish a predictive law and no capital action follows from it.
