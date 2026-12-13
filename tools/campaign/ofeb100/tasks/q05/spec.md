# Q05 Iceberg-compatible replenishment from a causal order replay

[OWNER] Implement `infer(case)` for one resting side and price. Reconstruct displayed orders, identify repeated depletion and restoration, and report the limits of origin attribution.

## Submission

[OWNER] Return exactly one fenced ```python block containing your module, with the closing fence on its own line. Only surrounding whitespace is allowed. Define `infer(case)`. The grader passes a decoded JSON object and expects a dict with plain JSON values (dict with string keys, list, str, int, or None). The module runs in an isolated subprocess. Use pure Python or `bisect`, `collections`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator`, and `typing` for computation. External I/O, reflective interpreter access and attribute-based string formatting are disallowed. Use f-strings if needed.

[OWNER] Use integer arithmetic throughout. Prices are ticks relative to a synthetic zero, quantities are contracts, and times are UTC epoch nanoseconds. Integers can exceed the exact binary64 range. Float literals, float conversion and true division are disallowed. Money is outside the task.

## Certified window

[OWNER] The input contains `window_start_ns`, `window_end_ns`, and `decision_time_ns` with start < end <= decision. The source-time window and receive cutoff are inclusive. `sessions` gives nonoverlapping objects with `session`, inclusive `open_ns` and exclusive `close_ns`. Start, end and decision must be in one session. Use these supplied UTC bounds across offset changes. `side` is `ask` or `bid` and `level_ticks` is the selected price. Buy aggression hits an ask and sell aggression hits a bid. `thresholds` contains positive `min_cycles` and `min_refill_qty`, and nonnegative `max_refill_ns`.

[OWNER] Each `events` record has `session`, `kind`, `event_time_ns` and `recv_time_ns` with event time <= receive time. Discard other sessions and records received after decision before resolving duplicates or corrections. A `snapshot` at exactly start gives `through_seq` and `orders`, an object mapping each live target order ID to its positive displayed quantity immediately before start, including before increments stamped at start. A `seal` at exactly end gives `through_seq` inclusive of every increment stamped at end. Markers do not consume sequences. Repeated markers of the same kind at the same time agree. Require all increments from snapshot watermark + 1 through seal watermark, each inside the window. A seal below the snapshot watermark is invalid. Every increment carries `seq`. Source time is nondecreasing with sequence. Process by sequence, including ties in source time. Retransmissions of a sequence have identical payload and source time and may have different receive times. Apply each sequence once. A later receipt can fill a gap once eligible. A snapshot inside the window cannot repair the history of that window, but can start a later window.

[OWNER] The increments are:
- `add`, `modify`, `cancel` affect only the selected side and level. All carry `order_id`. An add has positive `qty` and introduces an ID unseen since the snapshot, counting snapshot IDs as seen. Modify has positive `qty` and replaces the displayed quantity of a seen, uncanceled ID, including an ID depleted to zero. Cancel removes a seen, uncanceled ID with positive displayed quantity. Canceled IDs remain seen and cannot return. Invalid operations or trade underflow invalidate replay.
- `trade` has unique `trade_id`, `price_ticks`, positive `qty`, `aggressor` in `buy`, `sell`, `unknown`, and `order_id`, which may be null. Trades at another price or known to aggress in the opposite direction have no effect. A positive trade at the level with unknown direction is unobservable. A positive trade in the selected direction at the level with null maker ID is unattributed. An attributed hit subtracts its quantity from the named displayed order, which must have had at least that amount. Keep a fully executed ID with quantity zero.
- `correct` has an earlier in-range `trade_id` and nonnegative replacement `qty`. The last eligible in-range correction by sequence replaces the total quantity at the original trade; zero busts it. Resolve corrections before checking trade evidence or replay. Corrections have no separate display effect.

## Count episodes and classify

[OWNER] A positive attributed hit that leaves its maker ID at zero opens exactly one opportunity. The next effective target mutation (add, modify, cancel or a positive attributed hit) consumes that opportunity, even if the event does not qualify or is too late. A consuming hit may open a new opportunity of its own. Other trades, including busts, and correction records do not consume opportunities. Use source-time lag from the depleting hit to the consuming mutation. Within `max_refill_ns` inclusive, count:
- One same-ID cycle if the next mutation is a modify of the depleted ID.
- One new-ID cycle if the next mutation is an add and total visible depth just after the hit was zero.

[OWNER] Credit `min(depleting_hit_qty, restored_qty)` contracts per cycle. No contracts are credited twice and a cancellation never opens an opportunity. Sum positive attributed execution, cycle counts and credited contracts over the window. A family qualifies if both its cycle count and credited contracts reach the supplied thresholds.

[OWNER] Return exactly `{"label": ..., "reason": ..., "metrics": ...}`. Check the following abstention reasons in order. Use label `ABSTAIN` and null metrics:
1. `session_boundary` if start, end and decision are not in one session.
2. `missing_snapshot` if the matching eligible start snapshot is absent.
3. `unsealed_window` if the matching eligible end seal is absent.
4. `sequence_gap` if the certified sequence range is invalid or incomplete.
5. `unknown_aggressor` if any surviving positive target-price trade has unknown direction.
6. `missing_maker_id` if any surviving positive target-direction trade at the level has a null order ID.
7. `invalid_display_replay` if an add, modify, cancel or attributed hit violates the displayed-order rules.

[OWNER] Otherwise report metrics with exactly `executed_qty`, `same_id_cycles`, `same_id_refill_qty`, `new_id_cycles`, `new_id_refill_qty`, and `iceberg_refill_qty_bounds`. The last is a two-element list [0, sum of both credited refill quantities]. It bounds attribution among the measured cycle quantities only. Zero can be attributed because ordinary display updates and independent new orders could account for all observed credits. The upper bound allows every credited contract to belong to a refresh. This is neither a hidden-reserve estimate nor a probability.

[OWNER] With metrics present, if both families qualify return `ABSTAIN` with `competing_patterns`. If only same-ID qualifies return `NATIVE_COMPATIBLE` with `same_id_replenishment`. If only new-ID qualifies return `SYNTHETIC_COMPATIBLE` with `new_id_replenishment`. Otherwise return `NO_PATTERN` with `below_thresholds`.

[OWNER] All events, sequence rules and thresholds define a synthetic protocol. The mapping from live order IDs or display updates to native reserve refresh, parent linkage for replacement orders, and any vendor-specific normalization are unavailable. The labels identify compatibility with shapes in this tape. Same-ID display changes and unrelated participants joining the level are alternative explanations. No candidate may claim verified iceberg origin or a live integration from these inputs.

[HYPOTHESIS] The predictive value of these patterns in ES is unvalidated and outside grading.

[OWNER] This non-risk-critical code assignment has an 8192-token completion budget and a 300-second grader budget. The hidden cases compare the complete result with fixed integer expectations.
