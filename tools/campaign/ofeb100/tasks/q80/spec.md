# Q80 — Declaring a result not actionable

[HYPOTHESIS] A measured trading result can be arithmetically positive and still not be actionable. A result is actionable only when every stated evidence gate is satisfied at the decision time; when any gate fails the correct declaration is `"not_actionable"` naming every gate that failed, not a favourable summary of the gates that passed. A positive gross edge that does not survive transaction costs, a sample whose effective size is hollowed out by overlapping windows, an in-sample fit, a result selected from a multiplicity of variants, and evidence that was not available at the decision time are each sufficient to make a result not actionable.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `assess(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `assess` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is an unknown leg.
- `contracts` is the positive integer number of contracts the result is sized for.
- `as_of` is the integer decision time, `as_of >= 0`.
- `evidence_cutoff` is the integer time at which the data used by the result became available, `evidence_cutoff >= 0`.
- `gross_ticks_per_trade` is the signed integer gross edge per trade in ticks of `leg`. It may be negative or zero.
- `round_trip_cost_ticks` is the integer per-trade round-trip transaction cost in ticks of `leg`, `round_trip_cost_ticks >= 0`.
- `n_trades` is the integer number of observed trades, `n_trades >= 0`.
- `effective_n` is the integer effective sample size after serial-dependence correction, `effective_n >= 0`.
- `sessions` is the integer number of distinct sessions contributing observations, `sessions >= 0`.
- `n_variants_tested` is the integer number of variants or parameters tried in the family the result was chosen from, `n_variants_tested >= 1`.
- `p_value_ppm` is the integer raw p-value of the result in parts per million, `0 <= p_value_ppm <= 1000000`.
- `alpha_ppm` is the integer significance threshold in parts per million, `1 <= alpha_ppm <= 1000000`.
- `validation` is the string provenance of the validation, one of `"walk_forward"`, `"in_sample"`, `"reused"`; any other value is malformed.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. `tick_cents` is 1250 for `leg = "outright"` and 250 for `leg = "calendar_spread"`.

[OWNER] Fixed gates, thresholds and precedence. Apply the early-return rules first, then evaluate every gate below on the remaining input. Constants owned by this task: `MIN_TRADES = 30`, `MIN_EFFECTIVE_N = 20`, `MIN_SESSIONS = 6`.

Return exactly `{"status": string, "blockers": list, "tick_cents": int, "net_edge_ticks": int, "net_edge_cents_per_trade": int, "position_edge_cents": int, "min_gross_ticks_for_positive_net": int}`. For each early return every integer field is 0 and `blockers` is empty.

1. If `contracts <= 0`, or `as_of < 0`, or `evidence_cutoff < 0`, or `round_trip_cost_ticks < 0`, or `effective_n < 0`, or `sessions < 0`, or `effective_n > n_trades`, or `n_variants_tested < 1`, or `p_value_ppm < 0`, or `p_value_ppm > 1000000`, or `alpha_ppm < 1`, or `alpha_ppm > 1000000`, or `validation` is not one of `"walk_forward"`, `"in_sample"`, `"reused"`, return status `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.

[OWNER] The gate vocabulary and its precedence order. Every gate is evaluated; a failing gate contributes its code to `blockers`. The codes, in the order they must appear in `blockers`, are exactly:

- `"insufficient_sample"` — fails when `n_trades < 30`, or `effective_n < 20`, or `sessions < 6` (any one of the three). A sample at the exact floor on all three sides passes; one unit below on any side fails. Overlapping observations lower `effective_n` even when `n_trades` is large, and the effective size binds.
- `"look_ahead_evidence"` — fails when `evidence_cutoff > as_of`. `evidence_cutoff == as_of` is admissible; `evidence_cutoff < as_of` is admissible.
- `"not_out_of_sample"` — fails when `validation != "walk_forward"`. Both `"in_sample"` and `"reused"` fail this gate.
- `"not_cost_positive"` — fails when `net_edge_ticks <= 0`, where `net_edge_ticks = gross_ticks_per_trade - round_trip_cost_ticks`. A zero net edge fails; a positive net edge passes. Transaction cost is charged once per trade on the leg's own tick value.
- `"not_significant_after_multiplicity"` — fails when `p_value_ppm * n_variants_tested > alpha_ppm`. Exact equality passes; one unit above fails. The product is exact integer arithmetic; the raw p-value is never compared to `alpha_ppm` on its own.

[OWNER] `blockers` contains every gate code that failed, each exactly once, ordered by the vocabulary above and never by input order. It is empty when every gate passes. `status` is `"not_actionable"` if `blockers` is non-empty and `"actionable"` if it is empty. There is no partial state: a result with a positive gross edge and one failing gate is `"not_actionable"`, and a `"not_actionable"` result never reports `net_edge_cents_per_trade` as 0 merely because a gate failed. `status` takes only `"invalid"`, `"unknown_leg"`, `"not_actionable"`, `"actionable"`, with precedence `"invalid"` before `"unknown_leg"` before the gate outcome.

[OWNER] Economics fields, computed exactly in integer cents and reported for `"not_actionable"` and `"actionable"` results alike: `tick_cents` is 1250 for `"outright"` and 250 for `"calendar_spread"`; `net_edge_ticks = gross_ticks_per_trade - round_trip_cost_ticks`; `net_edge_cents_per_trade = net_edge_ticks * tick_cents`; `position_edge_cents = net_edge_cents_per_trade * contracts`; `min_gross_ticks_for_positive_net = round_trip_cost_ticks + 1`, the smallest integer gross edge in ticks that clears `"not_cost_positive"`. A negative `net_edge_ticks` produces negative cents. The result is independent of the order of any input list, though this packet carries no lists; it must also be independent of repeated calls with no shared state.

## Provenance

[OWNER] No register row exists for Q80: the register's Q-table has rows for Q01–Q20 only, so this task states its reuse and gap inline rather than citing a row that does not exist. Reused directly from E04 `aggregate.py`: the predeclared-sample floors (`n >= min-n` pooled independent events, events in at least six sessions), the rule that the leave-one-session-out minimum must hold at every stop and that a screen is not accepted on a pooled aggregate alone, and the multiple-testing correction discipline — reused here as the three sample gates (`n_trades`, `effective_n`, `sessions`), the rule that a large raw count does not rescue a hollow effective sample, and the rule that a raw p-value selected from a family of `n_variants_tested` variants is not significant without multiplicity control. Reused from E02 `flow_engine.py`: observations carry the clock on which they became available and are evaluated point-in-time — reused here as `evidence_cutoff <= as_of`; evidence that reached us after the decision time cannot make a result actionable. Reused as a behavioural reference only from E03 `label_outcomes.py`: the concept that a round-trip transaction cost is charged once per trade and subtracted from the gross edge (`COST = 1.0` tick in its cost model). E03 prices and costs are float ticks and it has no integer-cent accounting, no 5000-cent point value and no calendar-spread handling; those ES economics and the 1250/250 tick split are an `[OWNER]`/`[EXCHANGE]` campaign rule derived from the CME contract table in BASELINE.md and are not claimed as an E03 capability. From E01 and E05 the comparison matrix and theory of operation are epistemic-status reference only: the register records commercial components as DIRECT, PARTIAL, CUSTOM or not built, and that a commercial classifier's output is a behavioural reference rather than ground truth, so no vendor screen is asserted as an oracle for actionability. No contribution is drawn from E06–E10: the register carries no verified vendor or owner protocol for declaring a backtest result actionable, and that gap is recorded rather than filled.

[OWNER] Added here, and owned by this task rather than presented as market behaviour: the synthetic result-summary packet, the closed gate vocabulary with its precedence order, the requirement that every failing gate is reported rather than the first one, the exact floors 30 / 20 / 6, the multiplicity product rule `p_value_ppm * n_variants_tested > alpha_ppm`, the admissibility rule `evidence_cutoff <= as_of`, the closed `validation` enumeration with both non-walk-forward values failing, the closed status vocabulary with early-return precedence, the complete-gate reporting for `"not_actionable"` results including their economics, and the exact integer-cent edge and position fields.

## Boundaries

[OWNER] All packets, legs, contracts, times, counts, p-values and edges are synthetic. No real licensed market data, vendor feed, absorption marker corpus, discovery or holdout records are used. This task controls no orders or capital and recommends no trade.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; the tick-to-cent factors 5000 (point), 1250 (outright) and 250 (calendar spread) are derived from that table. No exchange rule about statistical sufficiency or actionability is asserted.
[VENDOR] No commercial screen, Flow.42 component, TTW detector, Bookmap or Rithmic behaviour is asserted or approximated; the register records no verified vendor actionability protocol in E01–E10. No equivalence or superiority claim is made.
[EMPIRICAL] The floors 30 trades, 20 effective observations and 6 sessions are `[OWNER]` control choices for this exercise; they are not measured properties of ES and are not claimed to be calibrated. E04's floors are a methodological reference, not a measurement supplied here. No base rate of actionable or non-actionable results in our data is stated.
[HYPOTHESIS] That a trading result can be summarised by these fields, that a single cost-per-trade subtraction is the whole of transaction-cost accounting, that exact integer p-value and multiplicity thresholds are the right form of significance control, and that passing all five gates is necessary and sufficient for a result to be declared actionable are unvalidated premises of this synthetic exercise; the task grades only faithful application of its stated rules, not whether such a result would make money in ES.
