# Q46 — Regime change with hysteresis and a false-alarm budget

[HYPOTHESIS] A rolling range expansion identifies a higher-volatility regime that persists long enough to matter for order placement. Detect regime changes on an ES tape with an explicit hysteresis band and account for every low-to-high entry against a stated false-alarm budget.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `classify(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `classify` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Prices are integer ticks, positive. Observation times are unique positive integers and observations may be supplied in any order.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `window` is the number of observations in the rolling range window.
- `enter_cents` and `exit_cents` are the regime thresholds in integer cents.
- `budget` is the maximum number of low-to-high entries allowed before the false-alarm budget is exceeded.
- `obs` is a list of `[t, px]` pairs, `t` ascending after sorting and `px` in integer ticks.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert a tick range to cents with the tick size for `leg`: outright 1250, calendar_spread 250.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "regime": string, "entries": int, "max_range_cents": int, "transitions": list}`.

1. If `window < 1`, or `enter_cents <= exit_cents`, or `budget < 0`, return status `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.
3. If fewer than `window` observations are present, return status `"warmup"`.
   For each early return, `regime` is `"low"`, `entries` is 0, `max_range_cents` is 0, and `transitions` is `[]`.
4. Otherwise sort `obs` ascending by `t`. Start in regime `"low"` with `entries` 0, `max_range_cents` 0 and `transitions` `[]`. For each index `i` from `window - 1` to `len(obs) - 1`, take the window of the last `window` observations ending at index `i` inclusive. Let `range_cents = (max(px) - min(px)) * tick_cents`, where `tick_cents` is 1250 for outright and 250 for calendar_spread. Update `max_range_cents` to the largest `range_cents` seen across evaluated windows.
5. At observation time `t = obs[i][0]`: if the current regime is `"low"` and `range_cents >= enter_cents`, set regime `"high"`, increment `entries`, append `[t, "low_to_high"]` to `transitions`. Otherwise if the current regime is `"high"` and `range_cents <= exit_cents`, set regime `"low"` and append `[t, "high_to_low"]`. If neither holds, the regime is unchanged. The band `exit_cents < range_cents < enter_cents` never causes a transition, so state persists in either direction; equality at `enter_cents` triggers entry and equality at `exit_cents` triggers exit.
6. After the final observation, set status `"budget_exceeded"` if `entries > budget`, otherwise `"ok"`. Equality `entries == budget` is within budget. `regime` is the final regime, `entries` the entry count, `max_range_cents` the peak evaluated window range, and `transitions` the ordered list of `[t, label]` transitions.

[OWNER] `status` takes only `"invalid"`, `"unknown_leg"`, `"warmup"`, `"ok"`, `"budget_exceeded"`; `regime` takes only `"low"` or `"high"`; transition labels take only `"low_to_high"` or `"high_to_low"`. Precedence among early returns is `invalid`, then `unknown_leg`, then `warmup`.

## Provenance

[OWNER] There is no Q46 register row in EVIDENCE-REGISTER.md; reuse and gap are stated inline. E02 `flow_engine.py` `_update_regime` (register row E02 records `ER/ChopState with hysteresis`) supplies the causal regime state machine structure: a warm-up floor before the first regime decision, a trailing look-back window, and hysteresis where a value between the lower and upper thresholds keeps the current state rather than changing it. E01 `FLOW42-MATRIX.md` ChopState records the commercial efficiency-ratio thresholds and hysteresis band as a behavioural reference only; no Flow42 equivalence is asserted. E04 `aggregate.py` is not cited for rolling-estimate causality: its register row describes a predeclared statistical screen only (pooled independent events, session floors, leave-one-session-out, bootstrap/BH), not a rolling estimator, so the trailing-window causality rule here is an `[OWNER]` contract rule.

[OWNER] Added here are the explicit range-based volatility statistic, the ES outright and calendar-spread tick economics in integer cents, the entry-count false-alarm budget, exact equality boundaries, input ordering and validation precedence, and the transition log. The exercise does not use efficiency ratio, bar overlap, or a confirmation streak, and does not regenerate market data or tune any threshold.

## Boundaries

[OWNER] All packets, tapes, thresholds and budgets are synthetic. No real licensed market data, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; no other exchange protocol or contract rule is asserted.
[VENDOR] Flow42 ChopState from E01 is a behavioural reference only. The range statistic and budget here are our definitions, not Flow42 behaviour, and no detector equivalence or superiority is claimed.
[EMPIRICAL] No measured market distribution or observed false-alarm rate is supplied.
[HYPOTHESIS] That range regime changes persist long enough to affect order placement is unvalidated. The budget is an owner control on this synthetic algorithm, not a market law.
