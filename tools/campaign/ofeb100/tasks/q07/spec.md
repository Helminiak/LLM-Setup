# Q07 Price and delta-share divergence across auction conditions

[OWNER] Implement `divergence(case)`. Compare current price displacement with the change in normalized aggressor delta from a prior bucket. Select gates from the current auction regime and report when missing direction prevents a decision.

## Submission

[OWNER] Return exactly one fenced ```python block containing your module, with the closing fence on its own line. Only surrounding whitespace is allowed. Define `divergence(case)`. The grader passes a decoded JSON object and expects a dict with plain JSON values (dict with string keys, list, str, int, or None). The grader checks two calls per case with fresh inputs in the same module and process. Each call must return normally and independently. Use pure Python or `bisect`, `collections`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator`, and `typing` for computation. External I/O, reflective interpreter access and attribute-based string formatting are disallowed. Use f-strings if needed.

[OWNER] Use integer arithmetic throughout. Prices are ticks relative to a synthetic zero, quantities are contracts, and times are UTC epoch nanoseconds. Integers can exceed the exact binary64 range. Float literals, float conversion and true division are disallowed. Money is outside the task.

## Certified buckets

[OWNER] The input contains `window_start_ns`, `split_ns`, `window_end_ns`, and `decision_time_ns` with start < split < end <= decision and equal source-time bucket durations. The prior bucket is [start, split) and the current bucket is [split, end]. `sessions` gives nonoverlapping objects with `session`, inclusive `open_ns` and exclusive `close_ns`. Start, split, end and decision must be in one session. Use the supplied UTC bounds across offset changes.

[OWNER] Each `events` record has `session`, `kind`, `event_time_ns` and `recv_time_ns` with event time <= receive time. Discard other sessions and records received after decision before resolving duplicates or corrections. An `anchor` at exactly start reports `through_seq` and `regime` immediately before start, including before increments stamped at start. A `seal` at exactly end reports `through_seq` inclusive of every increment stamped at end. Markers do not consume sequences. Repeated markers of the same kind at the same time agree. Ignore increments outside the certified sequence range. Require every increment from anchor watermark + 1 through seal watermark, each inside the two buckets. A seal below the anchor watermark is invalid. Every increment carries `seq`. Source time is nondecreasing with sequence. Process by sequence, including ties in source time. Retransmissions of a sequence have identical payload and source time and may have different receive times. Apply each sequence once. A later receipt may fill a gap once eligible. An anchor inside the window cannot repair that window but can certify the beginning of a later window.

[OWNER] The increments are:
- `auction` carries `regime` in `balanced`, `initiative` or `transition`. The anchor uses the same names. Apply all regime updates at each source timestamp in sequence order, using the final state at that timestamp. Establish the prior regime at start and the current regime at split, after any same-time updates. A change after either bucket's opening timestamp and inside that bucket invalidates the comparison, including a change at end. A change exactly at split is allowed. If either bucket opens in `transition`, abstain. Repeated updates with the same final state as the preceding state do not constitute a change.
- `mark` carries `price_ticks`. Use the marks at exactly split and end, taking the highest sequence for each if there are multiple. Other marks are ignored. Marks are synthetic benchmark prices independent of individual prints.
- `trade` carries unique `trade_id`, positive `qty`, and `aggressor` in `buy`, `sell`, `unknown`. Use the trade's original source timestamp to place its quantity into a bucket.
- `correct` has an earlier in-range `trade_id` and nonnegative replacement `qty`. The last eligible in-range correction by sequence replaces the total quantity of the original trade. Zero busts it. Direction and bucket do not change. Corrections do not contribute standalone volume.

## Exact divergence test

[OWNER] Inputs supply `thresholds` for each of `balanced` and `initiative`: positive integer `min_volume`, `min_price_ticks` and `min_delta_shift_bps` (at most 20000). Apply the **current** regime's thresholds to both buckets and the price and delta tests. The prior bucket is the sole baseline. Its regime may differ at the split. The gate is a benchmark rule for these two buckets and carries no claim about statistical significance.

[OWNER] In each bucket compute volume V = buy + sell + unknown, and a feasible delta interval [L, H] = [buy - sell - unknown, buy - sell + unknown]. An unknown contract could be assigned either direction. Compute exact numerators `shift_low_num` = current L × prior V − prior H × current V and `shift_high_num` = current H × prior V − prior L × current V. Their common denominator `shift_den` = prior V × current V is reported unreduced. These bounds describe change in delta divided by bucket volume. Define `price_change_ticks` = end mark − split mark. Let T = min_delta_shift_bps × shift_den. One basis point is 1/10000 in share units. Compare scaled interval endpoints without rounding.

[OWNER] Return exactly `{"label": ..., "reason": ..., "metrics": ...}`. First check these reasons in order. For each, use label `ABSTAIN` and null metrics:
1. `session_boundary` if all four times are not in one session.
2. `missing_anchor` if the matching eligible anchor is absent.
3. `unsealed_window` if the matching eligible seal is absent.
4. `sequence_gap` if the certified range is invalid or incomplete.
5. `unstable_auction` if either bucket opens in transition or changes regime inside the bucket as defined above.
6. `missing_boundary_mark` if the split or end mark is absent.
7. `insufficient_volume` if prior or current V is below the current regime's minimum.

[OWNER] Otherwise metrics has exactly `prior_regime`, `current_regime`, `prior_volume`, `current_volume`, `prior_delta_bounds`, `current_delta_bounds`, `price_change_ticks`, `shift_low_num`, `shift_high_num`, and `shift_den`. Delta bounds are two-element lists [L, H]. Keep metrics for all remaining outcomes, including abstention:
- If absolute price displacement is below the price minimum, return `NO_DIVERGENCE` with `price_below_threshold`.
- For a qualifying rise, use the bearish predicate 10000 × n <= −T for an interval endpoint numerator n. For a qualifying fall, use the bullish predicate 10000 × n >= T. If both endpoints satisfy the applicable predicate, return `BEARISH_DIVERGENCE` or `BULLISH_DIVERGENCE` respectively, with `robust_opposition`.
- If only one endpoint satisfies it, return `ABSTAIN` with `unknown_direction_straddles_gate`.
- If neither endpoint satisfies it, return `NO_DIVERGENCE` with `delta_below_threshold`.

[OWNER] Events, marks, regimes, session bounds and thresholds define a synthetic feed contract. Live aggressor flags and correction semantics, an auction regime classifier, and vendor recovery guarantees are unavailable. The benchmark supplies regime labels and makes no claim they can be obtained in a live integration.

[HYPOTHESIS] Whether divergence predicts a move or produces positive expectancy is unvalidated and outside grading.

[OWNER] This non-risk-critical code assignment has an 8192-token completion budget and a 300-second grader budget. The hidden cases compare the complete result with fixed integer expectations.

## Provenance

[OWNER] EVIDENCE-REGISTER Q07 (PARTIAL). Reuse E02, evidence/flow_engine.py lines 183–212 and 234–239, for buy-positive and sell-negative contract totals and completed aggressor groups. Each synthetic trade represents one completed group at its completion timestamp. The owner adds replacement quantities, explicit unknown direction, two certified buckets, exact delta-share bounds and gates keyed to the second auction. No decay is applied.

[VENDOR] E01, evidence/FLOW42-MATRIX.md rows VolImbalance and Auction Engine, and E09 are behavioural context only. The matrix distinguishes TTW Market Volume Imbalance from footprint diagonal imbalance and records diagonal clusters and the full 17-state classifier as unbuilt in the comparison engine. E05, evidence/THEORY_OF_OPERATION.md lines 10–12, describes shared auction context. No vendor output determines a label.

## Boundaries

[OWNER] This is a descriptive comparison. Regimes are inputs. Live wire mappings, footprint clusters, order priority, execution, risk decisions and commercial equivalence are outside scoring. No order-book modifications are supplied. A zero replacement cancels a group's contribution.

[EXCHANGE] No exchange rule or real session calendar is needed. [EMPIRICAL] No measured performance or calibration is asserted. No discovery or holdout markers are used. [HYPOTHESIS] The result gives no evidence by itself that a reversal will follow.
