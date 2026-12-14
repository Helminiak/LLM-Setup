# Q43 — Adverse selection after a passive fill

[OWNER] Implement `assess_markouts(data)`. Given authoritative passive execution reports and top-of-book snapshots, separate spread capture at each fill from the subsequent midpoint move. Report the cost-adjusted markout of each distinct execution and the amount of fill exposure for which the markout is observable.

## Provenance

- [OWNER] E02 (`evidence/flow_engine.py`, `on_trade`, `_agg_complete`, `on_second`) supplies the distinction between individual trade prints, passive-order grouping and time-indexed best bid/ask observations. Reuse those distinctions. This task adds a report-ID-based fill ledger and quote-to-fill alignment with separate market and receipt clocks.
- [OWNER] E03 (`evidence/label_outcomes.py`, `outcome`) separates the event from its forward price response and charges research costs once. Reuse that separation. Here the entry is an observed passive execution and the explicit per-contract fee replaces the simulated trade costs and exit in E03.
- [VENDOR] E01 (`evidence/FLOW42-MATRIX.md`, VolDynamics and AbsorptionMap rows) records detector coverage for absorbed volume and DOM defense. The matrix provides behavioural context. No detector trace enters the score.

## Boundaries

- [EXCHANGE] The ES contract unit is 5,000 cents per index point per contract. The outright tick is 1,250 cents and the calendar-spread tick is 250 cents per contract. Source is the [CME ES contract specification](https://www.cmegroup.com/markets/equities/sp/e-mini-sandp500/specs), as recorded in the packet baseline.
- [VENDOR] The packet does not establish vendor execution-report identity, correction, or callback semantics for the supplied interface. Vendor wire formats and lifecycle behavior are outside scope.
- [OWNER] Authoritative reports, snapshots on their stated clock, the identity fields, time thresholds, and fee model below define a synthetic offline diagnostic. Order admission, live position and P&L accounting, cancel/reconnect state machines, stop execution, and emergency controls are outside the API.
- [EMPIRICAL] Fixtures are synthetic. The packet supplies no linked sample of proprietary passive fills with contemporaneous quotes for this diagnostic.
- [HYPOTHESIS] Whether markouts predict future execution losses, and whether losses reflect informed flow rather than another source of price movement, require independent evidence. The graded direction label describes only the observed midpoint move.

## Candidate contract

[OWNER] Return a single fenced ```python block containing a Python module with `assess_markouts(data)`. Return the value from the function. Use pure computation with Python's standard library, and keep calls independent. Available imports are `__future__`, `bisect`, `collections`, `copy`, `dataclasses`, `decimal`, `enum`, `fractions`, `functools`, `heapq`, `itertools`, `math`, `operator`, `random`, `statistics`, `types`, and `typing`. The grader supplies the same JSON-compatible input twice in one process and grades the second return. Inputs follow the stated schemas, so handling malformed records is outside scope.

[OWNER] `data` is a dict with `decision_time_ns` (an inclusive analysis receipt cutoff), `fills` (list), and `quotes` (list). All IDs, timestamps, price ticks, contracts and cents are integers. All times are nanoseconds on a common clock, with `event_time_ns <= recv_time_ns` on every record. Prices are ticks relative to a fixed but arbitrary origin within each `(session_id, book)`. The only values of `book` are `"outright"` and `"calendar"`, each identifying one instrument per session. Input order is arbitrary.

- [OWNER] Each fill is a dict with `exec_id`, `order_id`, `session_id`, `book`, `event_time_ns`, `recv_time_ns`, `side` (+1 buy, -1 sell), `fill_ticks`, `contracts` (>0), and `fee_cents_per_contract` (>=0). Each report describes an actual passive execution. A replay repeats all fields other than receipt time, with the same globally unique `exec_id`. Different execution IDs can be partial fills of the same order. The input contains no busts or corrections.
- [OWNER] Each quote is a dict with `quote_id` (globally unique), `session_id`, `book`, `event_time_ns`, `recv_time_ns`, `bid_ticks`, and `ask_ticks`. Every snapshot is authoritative for its timestamp, including locked or crossed snapshots.

[OWNER] Admit every distinct execution with at least one report received by the cutoff. Fill age is unrestricted. A quote is eligible for anchor time `a` if it matches the execution's session and book, its receipt time is at most the analysis cutoff and its event time is at most `a`. Use the lexicographically greatest `(event_time_ns, recv_time_ns, quote_id)` among eligible snapshots. The chosen snapshot is usable only if `a - event_time_ns <= 1000000000` and `bid_ticks < ask_ticks`. An unusable latest snapshot leaves that anchor missing. Evaluate both anchors from the analysis-time information set, including eligible snapshots that were received after their anchor. This is retrospective measurement.

[OWNER] The fill anchor is the execution event time. The horizon anchor is exactly 5,000,000,000 ns later. Return one row per admitted execution, sorted by increasing `exec_id`. Each row has exactly these keys.

- [OWNER] `exec_id`, `order_id`, `side`, `contracts`, and `fee_cents`, where the fee is contracts times the stated per-contract fee.
- [OWNER] `status` uses the first applicable value. In order, these are `"pending_horizon"` if the horizon anchor exceeds the decision cutoff, `"missing_fill_quote"` if the fill anchor has no usable quote, `"missing_horizon_quote"` if the horizon anchor has no usable quote, or `"marked"` otherwise. Equality to the cutoff matures the horizon.
- [OWNER] The five additional keys are `capture_cents`, `drift_cents`, `gross_cents`, `net_cents`, and `selection`. All five are null on any status other than `"marked"`. For a marked row, let `f = bid_ticks + ask_ticks` at the fill anchor and `h = bid_ticks + ask_ticks` at the horizon anchor, both in half-ticks. Let `m = tick_cents / 2` (625 outright or 125 calendar) and `q = side * contracts * m`. Then capture is `q * (f - 2 * fill_ticks)`, drift is `q * (h - f)`, gross is capture plus drift, and net is gross minus that row's fee. `selection` is `"adverse"` for negative drift, `"flat"` for zero drift, and `"favorable"` for positive drift. A positive net can coexist with adverse selection.

[OWNER] Return exactly `{"rows": [...], "totals": {...}}`. Totals contain `executed_contracts`, `marked_contracts`, `fee_cents` across all rows, and `marked_fee_cents` across marked rows (zero for empty sums). Totals also contain `capture_cents`, `drift_cents`, `gross_cents`, and `net_cents`, each a sum over marked rows or null when no row is marked. These sums describe the scored subset, including when exposure is only partially marked. All money is integer cents. There are no interval or distribution outputs.

## Risk and verification

[OWNER] The diagnostic is risk-critical because a doubled fill, wrong partial-fill exposure, or stale mark can misstate inventory toxicity used by risk operators. It reports markouts only. It neither manages capital nor reconstructs realized/unrealized account P&L. The scored invariants are `no_duplicate_execution`, `partial_fill_correctness`, and `failsafe_on_stale_or_unknown`. Cases cover admission, replay and partial fills, exact timing and quantity boundaries, precedence, and interactions. The enclosed mutations are author-written. Independent challenge remains a separate acceptance step.
