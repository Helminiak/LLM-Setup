# Q78 — Signal decay and re-estimation cadence

[HYPOTHESIS] A fitted signal loses strength as sessions pass, and an estimate fitted from market observations is only usable while its input data was available at the time it was fitted and at the time the decision is taken. Reconstruct the decayed signal at each decision, flag estimates that are due for re-estimation under the stated cadence, and reject any decision that relies on an estimate re-fitted using data that was not yet available at decision time.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `decay_signal(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `decay_signal` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `half_life_sessions` is a positive integer `H`: the half-life in whole sessions.
- `floor_milli` is an integer `F` with `0 <= F <= 1000`: the lowest decay weight, in thousandths, that the weight may take.
- `cadence_sessions` is a positive integer `C`: the re-estimation cadence in whole sessions.
- `estimates` is a list of `[est_id, fit_session, data_through_session, fitted_ticks]`. `est_id` is a positive unique integer; `fit_session >= 0` is the integer session in which the estimate was fitted; `data_through_session >= 0` is the newest session of data used to fit it; `fitted_ticks` is the signed integer signal value at fit time. Estimates may be empty.
- `decisions` is a list of `[decision_id, decision_session, est_id, claimed_ticks]`. `decision_id` is a positive unique integer; `decision_session >= 0` is the integer session of the decision; `est_id` names an estimate; `claimed_ticks` is the signed integer decayed value the backtest claims to use. Decisions may be empty.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert a tick value to cents with `tick_cents` for `leg`: outright 1250, calendar_spread 250.

[OWNER] Exact decay rule. For a decision on an estimate whose age in whole sessions is `age = decision_session - fit_session` (with `age >= 0`):

- `steps = age // H` (number of whole half-lives elapsed, integer floor division);
- `weight_milli = max(F, 1000 // (2 ** steps))`;
- `decayed_ticks = sign(fitted_ticks) * ((abs(fitted_ticks) * weight_milli) // 1000)`, where the division truncates toward zero and `sign(0)` is treated as non-negative.

Thus the weight is 1000 for `0 <= age < H`, 500 for `H <= age < 2H`, 250 for `2H <= age < 3H`, and so on, never falling below `floor_milli`. This is the only permitted decay arithmetic; no float scaling and no per-session compounding of a rounded value are allowed.

[OWNER] Estimate causality and re-estimation cadence. An estimate is contaminated if `data_through_session > fit_session`, because it was fitted using data from after its own fit session. An estimate is not available for a decision if `fit_session > decision_session`. In either case the decision is `"lookahead"`: set `decayed_ticks = 0` and do not compute decay. Otherwise `age = decision_session - fit_session`, `decayed_ticks` is computed by the exact decay rule, and the verdict is `"mismatch"` if `claimed_ticks != decayed_ticks`; else `"reestimate_due"` if `age >= C`; else `"ok"`. A re-estimate that uses data not yet available at the decision time must be rejected as lookahead, never accepted as `"ok"` or `"reestimate_due"`.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "assigned": list, "total_decayed_ticks": int, "claimed_total_ticks": int, "lookahead_count": int, "due_count": int, "discrepancy_ticks": int, "discrepancy_cents": int, "total_decayed_cents": int, "claimed_total_cents": int}`. For each early return, every integer field is 0 and `assigned` is empty.

1. If `half_life_sessions <= 0`, `cadence_sessions <= 0`, `floor_milli < 0`, `floor_milli > 1000`, any `est_id <= 0`, any `decision_id <= 0`, any `fit_session < 0`, any `data_through_session < 0`, any `decision_session < 0`, any duplicate `est_id`, or any duplicate `decision_id`, return status `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.
3. If any decision names an `est_id` that is not in `estimates`, return status `"unknown_estimate"`.

[OWNER] Otherwise every decision is evaluated and gets exactly one verdict, from `"lookahead"`, `"mismatch"`, `"reestimate_due"`, `"ok"`, using the precedence above: lookahead takes precedence over mismatch, and mismatch takes precedence over reestimate_due.

[OWNER] `assigned` is `[[decision_id, decayed_ticks, verdict], ...]`: one entry for every decision, ascending by `decision_id`. `decayed_ticks` is 0 for a `"lookahead"` decision. No decision is dropped and none appears twice.

[OWNER] `total_decayed_ticks` is the sum of `decayed_ticks` over all decisions, each decision counted once; `claimed_total_ticks` is the sum of `claimed_ticks` over all decisions; `lookahead_count` is the number of decisions with verdict `"lookahead"`; `due_count` is the number of decisions with verdict `"reestimate_due"`; `discrepancy_ticks = claimed_total_ticks - total_decayed_ticks`; `total_decayed_cents = total_decayed_ticks * tick_cents`; `claimed_total_cents = claimed_total_ticks * tick_cents`; `discrepancy_cents = discrepancy_ticks * tick_cents`.

[OWNER] `status` takes only `"invalid"`, `"unknown_leg"`, `"unknown_estimate"`, `"lookahead"`, `"value_mismatch"`, `"reestimate_due"`, `"ok"`, with the precedence of the numbered rules above and then: if any decision's verdict is `"lookahead"` the status is `"lookahead"`; else if any decision's verdict is `"mismatch"` the status is `"value_mismatch"`; else if any decision's verdict is `"reestimate_due"` the status is `"reestimate_due"`; else `"ok"`. The result is independent of the order of `estimates` and `decisions` in the input.

## Provenance

[OWNER] Q78 builds on the existing register without inventing a vendor re-estimation protocol. Reused directly: E02 `flow_engine.py` — every signal is stamped on the causal clock that produced it and evaluated point-in-time, reused here as the rule that an estimate may only consume data through its fit session and a decision may only use an estimate fitted at or before its session. E03 `label_outcomes.py` — integer tick and cent accounting with exact integer arithmetic, reused as the tick-to-cent conversion and the rule that decay is computed in integer ticks, never float accumulation. E04 `aggregate.py` — causal definitions are fixed before evaluation and the freeze/validation separation is required, reused as the rule that re-estimation inputs must already exist when the estimate is fitted and no later data may rewrite an earlier estimate. No contribution is drawn from E01/E05 Flow.42 or E06 Flow.42 REA: those dossiers describe absorption, auction and structure components, not signal-decay or re-estimation cadence, and no such component is asserted here. The register carries no verified commercial signal-decay calibration or re-estimation schedule in E01–E10; that gap is recorded rather than filled with a vendor claim.

[OWNER] Added here, and owned by this task rather than presented as market behaviour: the synthetic estimate/decision ledger contract, the exact integer half-life weight formula with `floor_milli`, the rule that `steps = age // H` so the half-life is in whole sessions, the cadence threshold `age >= C` producing `"reestimate_due"`, the contamination rule `data_through_session > fit_session`, the availability rule `fit_session > decision_session`, the closed status and verdict vocabularies with explicit precedence, and the exact discrepancy arithmetic. The exercise does not calibrate a half-life from market data, forecast alpha decay, implement a vendor re-estimation scheduler, or reproduce any commercial strategy lifecycle.

## Boundaries

[OWNER] All packets, estimates, decisions, sessions and tick values are synthetic. No real licensed market data, vendor estimate feed, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; the tick-to-cent factors 5000 (point), 1250 (outright) and 250 (calendar spread) are derived from that table. No exchange rule about signal decay or re-estimation is asserted.
[VENDOR] No commercial trading system, Flow.42 component, TTW detector, NinjaTrader strategy lifecycle or Bookmap behaviour is asserted or approximated; the register records that no verified vendor decay or re-estimation schedule exists in our evidence. No equivalence or superiority claim is made.
[EMPIRICAL] No measured half-life, alpha-decay curve, optimal cadence, floor or prevalence of look-ahead re-estimation is supplied; `half_life_sessions`, `floor_milli`, `cadence_sessions`, `fitted_ticks` and session times are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That signal strength decays by a fixed half-life measured in whole sessions, that a floor weight is appropriate, that re-estimation is due at a fixed session cadence, and that an estimate fitted through data after its fit session or after a decision session is a capital-relevant look-ahead defect are unvalidated premises of this synthetic exercise; the task grades only faithful integer decay, cadence classification and rejection of an estimate that used data not available at decision time.
