# Q88 — Is the conditioning variable a proxy for time of day?

[HYPOTHESIS] A conditioning variable that separates outcomes only because it sorts observations by time of day is a time-of-day proxy, not an independent conditioning variable. A valid test must reject such a variable before estimating an effect, and an effect that changes sign or crosses zero under a time-of-day control does not survive that control.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `assess(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `assess` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered.

- `bucket_minutes` is a positive integer width of a time-of-day bucket.
- `proxy_pct` is an integer in `0..100`, the pure-observation percentage threshold at or above which the variable is a proxy.
- `observations` is a non-empty list of `[t, v, y]` observations. `t` is the minute of day, `0 <= t <= 1439`; `v` is the conditioning state, exactly `0` or `1`; `y` is the net outcome in integer half-tick units, already net of costs, and may be negative, zero or positive. Each observation joins the time bucket `b = t // bucket_minutes` (floor division), independent of the order in which observations are listed.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "total_obs": int, "pure_obs": int, "adjusted_num": int, "adjusted_den": int, "unadjusted_num": int, "unadjusted_den": int, "effect_sign": int}`.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"`, reason `"invalid"`, and every integer field 0. Every non-conforming input must return this dict and must not raise.
   - `bucket_minutes` is missing, is not an integer, or is `<= 0`;
   - `proxy_pct` is missing, is not an integer, is `< 0`, or is `> 100`;
   - `observations` is missing, is not a list, or is empty;
   - an observation is not a three-element list `[t, v, y]`;
   - `t` is not an integer, is `< 0`, or is `> 1439`;
   - `v` is not an integer or is not `0` or `1`;
   - `y` is not an integer.

2. **Time buckets and proxy test.** For each bucket `b = t // bucket_minutes`, let `n0` and `n1` be the counts of observations with `v == 0` and `v == 1`, and let `S0` and `S1` be the corresponding sums of `y`. A bucket is **pure** when `n0 == 0` or `n1 == 0`. `total_obs` is the number of observations. `pure_obs` is the sum of `n0 + n1` over pure buckets. The variable is a time-of-day proxy, and returns status `"proxy"`, reason `"proxy"`, with `total_obs` and `pure_obs` reported and `adjusted_num`, `adjusted_den`, `unadjusted_num`, `unadjusted_den`, `effect_sign` all 0, when `100 * pure_obs >= proxy_pct * total_obs` (equality is a proxy; a bucket is judged from its own observations only, never from the global `v` distribution). The proxy test precedes all effect computation.

3. **Unadjusted and time-of-day-controlled effect.** Only when the variable is not a proxy:
   - Let `n0`, `n1` be total counts and `S0`, `S1` total outcome sums over **all** observations, including pure buckets. The unadjusted difference is `unadjusted_num = S1 * n0 - S0 * n1` over `unadjusted_den = n1 * n0`.
   - The time-of-day-controlled (stratified) difference is `adjusted_num = sum_b (S1_b * n0_b - S0_b * n1_b)` over `adjusted_den = sum_b (n0_b * n1_b)`, summed over all buckets.
   - Both fractions are reported raw and unreduced: never divide by a gcd, and use exact integer arithmetic only. `effect_sign` is `1` when `adjusted_num > 0`, `-1` when `adjusted_num < 0`, and `0` when `adjusted_num == 0`.

4. **Survival classification.** With the effect fields computed, apply this precedence:
   - `adjusted_num == 0` → status `"vanishes"`, reason `"zero_adjusted_effect"`;
   - otherwise `unadjusted_num == 0` → status `"vanishes"`, reason `"unadjusted_zero"`;
   - otherwise the signs of `adjusted_num` and `unadjusted_num` differ → status `"vanishes"`, reason `"sign_flip_under_control"`;
   - otherwise → status `"survives"`, reason `"same_sign_under_control"`.

[OWNER] `status` takes only `"invalid"`, `"proxy"`, `"vanishes"`, `"survives"`. `reason` takes only `"invalid"`, `"proxy"`, `"zero_adjusted_effect"`, `"unadjusted_zero"`, `"sign_flip_under_control"`, `"same_sign_under_control"`. The result must be independent of the order of `observations` and of replaying the same packet in a fresh call. An empty observation set is invalid (`"invalid"`, `"invalid"`) and produces no division or comparison of a zero denominator; on the non-proxy branch both groups and at least one mixed bucket are guaranteed, so `adjusted_den > 0` and `unadjusted_den > 0`.

## Provenance

[OWNER] No evidence-register Q-row exists for Q88: the register's assignment table has rows for Q01–Q20 only, and none is invented for Q88; reuse and gap are stated inline here. The nearest existing register entry is Q11 minute-of-day baseline (E03 baseline construction, E04 session-block statistics), whose concern that a minute-of-day effect requires a causal prior-observation baseline is reused only as the motivation for controlling time of day by stratification. E04 `aggregate.py` is cited for the methodological requirement that a causal definition is fixed before evaluation and that pooled statistics are checked against session-deletion robustness; neither its bootstrap nor its BH loop is used here. E03 `label_outcomes.py` is cited as a behavioural reference for direction/session matching only; E03 works in float ticks (`TICK = 0.25`, `COST = 1.0`), has no integer-cent accounting and no calendar-spread handling. Integer-cent arithmetic, the 5000-cent point value and the 1250/250 outright/spread tick split are `[OWNER]`/`[EXCHANGE]` campaign rules and are never cited to E03 or claimed as an E03 capability; this task grades pre-transformed integer half-tick outcomes only and performs no cents arithmetic. E01/E05 Flow.42 and theory-of-operation material are not an oracle: no commercial detector is claimed to implement this test, and no equivalence or superiority claim is made.

[OWNER] Added here and owned by this task rather than presented as market or vendor behaviour: the synthetic packet contract, the bucket-purity proxy rule and its percentage threshold, the exact rational stratified estimator with raw un-reduced numerator and denominator, the sign and zero-crossing classification order, and the closed status/reason vocabularies. The exercise does not implement a live research pipeline, regenerate bootstrap intervals, correct a variant family or rank a shortlist.

## Boundaries

[OWNER] All packets, clocks, buckets, conditioning labels and outcomes are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records are used. This research-judgement exercise controls no orders or capital.
[EXCHANGE] No exchange protocol, contract economics or price arithmetic is asserted; outcomes are pre-computed integer half-tick units. The 5000-cent point value and 1250/250 ES outright/spread tick split are `[OWNER]`/`[EXCHANGE]` campaign rules referenced only to keep integer accounting discipline and are not graded or attributed to E03.
[VENDOR] Flow.42, TTW, Bookmap and Rithmic behaviour is not asserted or approximated. No equivalence or superiority claim is made.
[EMPIRICAL] No measured proxy rate, time-of-day effect, bucket width or threshold is supplied; `bucket_minutes` and `proxy_pct` are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That a conditioning variable can be confounded with time of day, that a pure-bucket occupancy threshold detects a proxy, that stratification by time buckets is the correct control, and that survival of the controlled sign establishes a non-proxy effect are stated premises of this synthetic exercise; the task grades faithful application of these stated rules, not the predictive value of any market signal.
