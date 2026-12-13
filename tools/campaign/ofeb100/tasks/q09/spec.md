# Q09 Quantity-weighted volume profile

[OWNER] Implement `volume_profile(case)`. Reconstruct the traded volume at each price, the volume point of control (VPOC), high- and low-volume nodes (HVN/LVN), and a contiguous value area from the trades and corrections known at the decision.

## Provenance

- Builds on E02 `profile_levels` (developing VPOC/VAH/VAL/HVN) and E01 Bookmap Market Profile (PARTIAL).
- The point-in-time price-volume profile and integer tick representation are reused directly from E02's
  established engineering.
- E01 is a behavioural/reference comparison only; its commercial profile is not mathematical ground truth.
- Q09 adds certified anchor/seal watermarks, correction/reinstatement handling, causal receipt filtering, and
  exact integer value-area coverage as `[OWNER]` benchmark semantics.
- The benchmark deliberately differs from E02's `profile_levels` adjacent-expansion tie-break: q09 chooses the
  lower adjacent tick, while E02's `up >= dn` chooses the upper tick on an equal tie.
- `vpoc_plateau.json`, `gap_wins_left_ties.json`, and `exact_target_and_adjacent_tie.json` pin the deliberate
  tie cases; no vendor rule is silently substituted.

## Boundaries

- `[OWNER]` defines the certified stream, corrections, nodes, and value-area arithmetic; live exchange recovery
  and correction guarantees are not asserted.
- Bookmap behaviour is `[VENDOR]` reference only; the benchmark's deliberate lower-tick tie rule is not a vendor
  claim.

[OWNER] Return exactly one fenced ```python block with its closing fence on a separate line. Surrounding whitespace is allowed. The grader passes a decoded JSON object to `volume_profile(case)`. Return plain dicts, lists, strings, integers and None, with string dict keys. Use pure Python. The grader also permits imports from `bisect`, `collections`, `dataclasses`, `enum`, `functools`, `heapq`, `itertools`, `operator` and `typing`. The module runs in an isolated subprocess. External I/O, reflective interpreter access and attribute-based string formatting are disallowed. Use integer arithmetic throughout. Float literals, float conversion and true division are disallowed. Prices are integer ticks relative to a synthetic zero. Quantities are integer contracts. Times are UTC epoch nanoseconds. Prices, quantities and intermediate products may exceed the exact binary64 range. There is no money calculation.

## Window and sequence evidence

[OWNER] The input has `start_ns`, `end_ns`, `decision_time_ns` with start < end <= decision, and integer `value_area_bps` in [1, 10000]. The profile window is [start, end). The `sessions` list supplies nonoverlapping objects with integer `session_id`, inclusive `open_ns` and exclusive `close_ns`. The entire window must fit one session. It may end exactly at session close. The decision may occur afterward. Use the supplied UTC session bounds across local offset changes.

[OWNER] Each object in `events` has `session_id`, `kind`, `event_time_ns` and `recv_time_ns`. Source time is at most receipt time. Consider only the chosen session and receipts at or before decision. An `anchor` at exactly start supplies integer `through_seq` for the last increment strictly before start. A `seal` at exactly end supplies `through_seq` for the last increment strictly before end. Markers use no sequence and matching retransmissions agree on their watermark. The seal may be stamped at session close. Other marker timestamps do not certify this window.

[OWNER] The certified range is anchor watermark + 1 through seal watermark, both ends inclusive. A lower seal watermark or a missing sequence makes the range unusable. Eligible increments in the certified range must have source time in [start, end). Apply them once each in increasing numeric `seq`, irrespective of arrival or list order. Retransmissions for a session and sequence agree on source time and payload and may differ in receipt time. A timely retransmission can fill a gap. Increments outside the certified range and records in other sessions have no effect. Source timestamps are nondecreasing within a session's sequence.

[OWNER] A `trade` increment carries `seq`, unique integer `trade_id` within its session, integer `price_ticks` and positive integer `qty`. A `correct` increment carries `seq`, `trade_id`, `price_ticks` and nonnegative `qty`. It replaces both price and total quantity of the original trade, with zero busting it. Use the last correction by sequence. A later positive replacement can reinstate a busted trade. Ignore corrections whose original trade is outside the certified range. The original trade's source time fixes window membership. The trade and correction stream is synthesized and has no other increment kinds.

## Profile statistics

[OWNER] Sum the positive final trade quantities at each price and use zero at every absent tick. Let lo and hi be the lowest and highest price with positive volume. When the profile is nonempty, hi − lo <= 4096. Output `bins` as a list of [tick, quantity] pairs for positive-volume ticks in ascending tick order and `total_qty` as their quantity sum. The `vpoc_tick` is the highest-volume tick, with the lower tick winning ties.

[OWNER] A node must be a positive-volume tick strictly between lo and hi. An HVN has strictly greater volume than both immediate one-tick neighbors. An LVN has strictly less volume than both immediate one-tick neighbors. Gaps supply zero-volume neighbors, gap ticks cannot be nodes, and ties do not qualify. Return `hvn_ticks` and `lvn_ticks` as ascending lists of ticks.

[OWNER] Start the value area at VPOC. While 10000 × included quantity < `value_area_bps` × total quantity, compare the immediately adjacent ticks outside the current area. A side beyond lo or hi is unavailable. Add the available tick with higher volume, with the lower tick winning ties. Add zero-volume ticks when selected. The area is one contiguous inclusive interval and never shrinks. Report `value_area` as [lower tick, upper tick, included quantity]. Check the threshold before each expansion. The whole crossing bin is included.

## Exact result

[OWNER] Return exactly `{"status": ..., "profile": ...}`. The complete accepted string vocabulary for `status`, in precedence order, is:

1. `SESSION_BOUNDARY` if the window fits no single session.
2. `MISSING_ANCHOR` if there is no eligible matching anchor.
3. `UNSEALED` if there is no eligible matching seal.
4. `SEQUENCE_GAP` if the certified range is invalid or incomplete.
5. `EMPTY` if the certified range leaves no positive trade quantity.
6. `OK` otherwise.

[OWNER] For `OK`, `profile` is a dict with exactly `bins`, `total_qty`, `vpoc_tick`, `hvn_ticks`, `lvn_ticks` and `value_area` as above. For the other statuses, `profile` is null. There are no other string-valued output fields.

[OWNER] The synthetic protocol and all analytical conventions above are supplied for this benchmark. Live vendor correction and recovery guarantees and any vendor-specific equivalence of the profile definitions are unspecified. This code assignment is non-risk-critical and has an 8192-token completion budget and a 300-second grading budget.
