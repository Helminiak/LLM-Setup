# Q74 — Estimator choice under small samples with a stated bias direction

[HYPOTHESIS] Under a small sample, an estimator is not merely a number: it carries a bias direction relative to the sample mean. Choosing an estimator whose realised direction contradicts the direction the policy requires is a decision defect, not a rounding difference. Select, from the estimators offered, one whose realised bias direction matches the required direction, using exact integer ratios only.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `choose_estimator(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Ratios and bias directions are decided by exact integer comparison, never by float division. Return a fresh JSON-native dict. The grader calls `choose_estimator` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `min_n` is the owner's minimum sample size, an integer; it must be at least 1.
- `bias_direction` is the required realised direction of the estimator relative to the sample mean: `"upward"`, `"downward"` or `"none"`; any other value is unknown.
- `observations` is a list of `[obs_id, ticks]`. `obs_id` is a positive unique integer; `ticks` is the signed integer observed tick change. Observations may be empty.
- `estimators` is a list of `[est_id, rule]`. `est_id` is a positive unique integer; `rule` names one of the offered estimators. Estimators may be empty.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. Convert an estimate in ticks to cents with `tick_cents` for `leg`: outright 1250, calendar_spread 250.

[OWNER] Let n = len(observations), S = sum of all `ticks`, sorted ascending observations be y[0] <= ... <= y[n-1], lo = y[0], hi = y[n-1]. Integer division uses floor toward negative infinity; `ceil_div(a, b) = -((-a) // b)`. Each rule produces one integer estimate `e` in ticks:

- `"min"`: e = lo
- `"max"`: e = hi
- `"mean_floor"`: e = S // n
- `"mean_ceil"`: e = ceil_div(S, n)
- `"median_low"`: e = y[(n - 1) // 2]
- `"median_high"`: e = y[n // 2]
- `"midrange_floor"`: e = (lo + hi) // 2
- `"midrange_ceil"`: e = ceil_div(lo + hi, 2)

[OWNER] Realised bias direction. For estimator `e` on this sample, define `signed_bias_num = n * e - S` and `signed_bias_den = n`; the exact signed bias of the estimate from the sample mean S/n is `signed_bias_num / signed_bias_den`. The realised direction is `"upward"` if `signed_bias_num > 0`, `"downward"` if `signed_bias_num < 0`, and `"none"` if `signed_bias_num == 0`. The comparison is exact integer multiplication; no division and no float is used.

[OWNER] An offered estimator is **admissible** if and only if its realised direction equals `bias_direction`. An estimator whose realised direction differs from the stated one is never admissible, even if its estimate is closer to the sample mean or its `est_id` is lower. `admissible_ids` is the ascending list of `est_id` values of admissible estimators.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "admissible_ids": list, "chosen_id": int, "chosen_rule": string, "estimate_ticks": int, "estimate_cents": int, "direction": string, "observation_count": int, "observation_sum_ticks": int, "signed_bias_num": int, "signed_bias_den": int}`. For each early return, every integer field is 0, `admissible_ids` is empty, and both strings are empty.

1. If any `obs_id <= 0`, any `est_id <= 0`, any duplicate `obs_id`, any duplicate `est_id`, or `min_n < 1`, return status `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.
3. If `bias_direction` is not one of `"upward"`, `"downward"`, `"none"`, return status `"unknown_bias"`.
4. If `n < min_n`, return status `"insufficient_sample"`.
5. If any offered `rule` is not one of the eight rules above, return status `"unknown_estimator"`.
6. If no offered estimator is admissible, return status `"no_admissible_estimator"`.

[OWNER] Otherwise status is `"ok"`. The chosen estimator is the admissible estimator with the smallest `est_id` (the tie-break is resolved by `est_id`, never by input list order or by the size of the bias). `chosen_id` and `chosen_rule` name it; `estimate_ticks` is its integer estimate `e`; `estimate_cents = estimate_ticks * tick_cents`; `direction` is its realised direction (which equals `bias_direction`); `observation_count = n`; `observation_sum_ticks = S`; `signed_bias_num = n * e - S`; `signed_bias_den = n`. The result is independent of the order of `observations` and `estimators` in the input. `status` takes only `"invalid"`, `"unknown_leg"`, `"unknown_bias"`, `"insufficient_sample"`, `"unknown_estimator"`, `"no_admissible_estimator"`, `"ok"`.

## Provenance

[OWNER] Q74 builds on the existing register without inventing a vendor estimator. Reused directly: E04 `aggregate.py` — the F4 screen's sample-size floor (`min_n` before evaluation) is reused as the rule that a declared minimum sample size is enforced before any estimate is produced, and the predeclared-definition discipline is reused as the rule that the required bias direction is fixed by the packet before the estimator is examined. E03 `label_outcomes.py` — integer tick and cent accounting with exact integer arithmetic and no float accumulation is reused as the rule that estimates in ticks convert to cents with the leg's exact tick value. E02 `flow_engine.py` — point-in-time causal definitions reused only in the weaker sense that the required direction is stated up front and not adjusted after seeing the sample. No contribution is drawn from E01/E05 Flow.42 or E06 Flow.42 REA; the register records that the F4 methodology requires LOSO, session-block bootstrap and BH correction, and this task does not claim to reproduce that validation pipeline — it grades the estimator-selection and bias-direction step alone, as a single decision under a predeclared direction. Added here and owned by this task rather than presented as market behaviour: the synthetic estimator catalogue (min, max, mean floor/ceil, median low/high, midrange floor/ceil), the realised-direction definition relative to the sample mean by exact integer cross-multiplication, the admissible-set rule and smallest-`est_id` tie-break, the closed status vocabulary with precedence, and the exact bias ratio encoding. The exercise does not estimate any population parameter, compute a confidence interval, run the F4 screen, or reproduce any vendor's estimator.

## Boundaries

[OWNER] All packets, observations, estimator lists, tick values and directions are synthetic. No real licensed market data, vendor feed, marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; the factors 5000 (point), 1250 (outright) and 250 (calendar spread) are derived from that table. No exchange rule about statistics is asserted.
[VENDOR] No commercial estimator, Flow.42 component, TTW detector, Bookmap behaviour or DR100 calibration is asserted or approximated. No equivalence or superiority claim is made. The estimator catalogue is this task's own.
[EMPIRICAL] No measured sampling distribution, small-sample bias magnitude, estimator variance or prevalence of estimator-choice defects is supplied; `min_n`, `ticks` and `bias_direction` are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That a small-sample estimator has a single realised bias direction relative to the sample mean, that "min"/"max" are strictly downward/upward when spread is non-zero, that a candidate can be required to pick an estimator whose direction is stated in advance, and that an estimator contradicting the stated direction must be excluded are unvalidated premises of this synthetic exercise; the task grades only exact realisation of the stated direction and the stated selection tie-break.
