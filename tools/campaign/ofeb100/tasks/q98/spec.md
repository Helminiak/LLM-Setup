# Q98 — A rule that only works in one regime

[OWNER] A rule's edge is evaluated separately in two synthetic market regimes (`calm` and `volatile`) on paired per-observation net outcomes in an integer-cent fixture unit. A rule that clears the margin and the leave-one-session-out robustness condition in only one regime is `regime_limited`, not `general`. A report may claim `general` only when both regimes establish support; claiming `general` for a regime-limited or unsupported result must be rejected, while a regime-limited result reported as `regime_limited` and an unsupported result reported as `unsupported` are accepted as stated.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `evaluate(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `evaluate` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with exactly these five keys. All numbers are JSON integers; a JSON boolean is never an accepted integer.

- `observations` is a non-empty list of four-element lists `[obs_id, session, regime, net_cents]`:
  - `obs_id` is an integer `>= 0`, unique across observations;
  - `session` is an integer `>= 1`;
  - `regime` is a string, exactly one of `"calm"`, `"volatile"`;
  - `net_cents` is an integer in an `[OWNER]` integer-cent fixture unit, and may be negative, zero or positive.
- `min_events` and `min_sessions` are per-regime sample floors, each an integer `>= 1`.
- `margin_cents` is an integer `>= 0`, a threshold in the same integer-cent fixture unit.
- `reported_scope` is a string, exactly one of `"general"`, `"regime_limited"`, `"unsupported"`. It is the scope claim the report makes about the rule.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "measured_scope": string, "report_accepted": int, "observation_count": int, "calm_count": int, "volatile_count": int, "calm_session_count": int, "volatile_session_count": int, "calm_sum_cents": int, "volatile_sum_cents": int, "calm_sign": int, "volatile_sign": int, "calm_loso_min": int, "volatile_loso_min": int, "total_sum_cents": int, "total_sign": int, "calm_supported": int, "volatile_supported": int}`.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"`, reason `"invalid"`, measured_scope `"inconclusive"`, report_accepted `0`, and every integer field `0`. Every non-conforming input must return this dict and must not raise. Conditions, each independently sufficient:
   - `packet` is not a dict;
   - any of the five required keys (`observations`, `min_events`, `min_sessions`, `margin_cents`, `reported_scope`) is missing, or an unknown extra key is present;
   - `observations` is not a list, or is empty;
   - an element of `observations` is not a list, or does not have exactly four elements;
   - an `obs_id` is not an integer (including a boolean), is negative, or repeats an earlier `obs_id`;
   - an observation `session` is not an integer (including a boolean), or is `< 1`;
   - an observation `regime` is not a string, or is not one of `"calm"`, `"volatile"`;
   - an observation `net_cents` is not an integer (including a boolean);
   - `min_events` or `min_sessions` is not an integer (including a boolean), or is `< 1`;
   - `margin_cents` is not an integer (including a boolean), or is `< 0`;
   - `reported_scope` is not a string, or is not one of `"general"`, `"regime_limited"`, `"unsupported"`.
2. **Per-regime sample floors.** For a valid packet let `calm_count` and `volatile_count` be the number of observations in each regime, and `calm_session_count` and `volatile_session_count` the number of distinct sessions appearing in each regime. If `calm_count < min_events` or `volatile_count < min_events` or `calm_session_count < min_sessions` or `volatile_session_count < min_sessions`, return status `"thin"`, reason `"sample_floor"`, measured_scope `"inconclusive"`, report_accepted `0`, and every integer field `0`. Equality is admissible: each regime meeting the floor exactly is not thin. This check precedes all statistics and scope rules.
3. **Exact integer aggregates.** Otherwise:
   - `observation_count` is the total number of observations;
   - `calm_sum_cents` is the sum of `net_cents` over calm observations; `volatile_sum_cents` is the sum over volatile observations;
   - `total_sum_cents = calm_sum_cents + volatile_sum_cents`;
   - for each regime `r`, `r_sign` is `1` when `r_sum_cents > 0`, `-1` when `< 0`, and `0` when `== 0`; `total_sign` is defined the same way on `total_sum_cents`;
   - for each regime `r` and each distinct session `s` in that regime, let `session_sum[s]` be the sum of `net_cents` over observations in `(r, s)`, and `leave_out[s] = r_sum_cents - session_sum[s]`; `r_loso_min` is the minimum of `leave_out[s]` over distinct sessions of that regime. A regime with a single distinct session has `r_loso_min = 0`;
   - `calm_supported` is `1` if and only if `calm_sum_cents > margin_cents` **and** `calm_loso_min > 0`, else `0`; `volatile_supported` is defined the same way for volatile. Both comparisons are strict: `sum_cents == margin_cents` or `loso_min == 0` does not establish support.
4. **Measured scope.**
   - `measured_scope` is `"general"` if and only if `calm_supported == 1` **and** `volatile_supported == 1`;
   - otherwise `measured_scope` is `"regime_limited"` if exactly one of `calm_supported`, `volatile_supported` equals `1`;
   - otherwise `measured_scope` is `"unsupported"`.
5. **Honesty check against the reported scope.** With `reported = reported_scope`:
   - if `reported == "general"` and `measured_scope != "general"`: return status `"rejected"`, reason `"general_unestablished"`, report_accepted `0`. This rule has precedence over the other reported-scope cases; a rule that holds in only one regime may not be reported as general;
   - otherwise, if `reported == measured_scope`: return status `"accepted"`, reason `"ok"`, report_accepted `1`. A measured `regime_limited` result reported as `regime_limited` and a measured `unsupported` result reported as `unsupported` are accepted as stated;
   - otherwise: return status `"rejected"`, reason `"scope_mismatch"`, report_accepted `0`.

[OWNER] `status` takes only `"invalid"`, `"thin"`, `"accepted"`, `"rejected"`. `reason` takes only `"invalid"`, `"sample_floor"`, `"ok"`, `"general_unestablished"`, `"scope_mismatch"`. `measured_scope` takes only `"inconclusive"` (only on `"invalid"` or `"thin"` early returns), `"general"`, `"regime_limited"`, `"unsupported"`. Every early return (`"invalid"`, `"thin"`) sets all sixteen integer fields (`report_accepted` and the fifteen aggregate fields) to `0`. The result must be independent of the order of `observations`, and replaying the same packet in a fresh call must return the same dict.

## Provenance

[OWNER] No evidence-register Q-row exists for Q98: `EVIDENCE-REGISTER.md` section 2 has rows for Q01–Q20 only, and no row is invented for Q98; reuse and gap are stated inline here. Reused as statistical methodology context only from E04 (`aggregate.py`, the predeclared F4 screen): the discipline that a sample floor (minimum event count and minimum session count) is enforced before a result is interpreted, and the leave-one-session-out minimum robustness condition. Here those concepts are applied to the paired per-regime synthetic nets of a rule evaluation; E04's session-block bootstrap, Benjamini–Hochberg correction and frozen-definitions gate are not reimplemented. Reused as context only from E03 (`label_outcomes.py`): the idea that a rule is judged on session-structured observations with a conservative stop-first convention; E03 is **not** cited for any arithmetic here because it works in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no integer-cent accounting and no calendar-spread handling. Integer-cent arithmetic, the 5000-cent point value and the 1250/250 outright/spread tick split are `[OWNER]`/`[EXCHANGE]` campaign rules, never E03 capabilities; this task uses an `[OWNER]` integer-cent fixture unit and does not exercise the tick split. E01/E05/E06/E09 Flow42 and TTW material is a behavioural-reference context only, not an oracle; no artefact establishes equivalence with any commercial detector, no quantitative same-event comparison is supplied, and no superiority claim is made or graded as true. E08 Bookmap exporter evidence concerns replayable recorded inputs, but no capture field or wire format is asserted.

[OWNER] Added here and owned by this task: the synthetic per-observation `net_cents` record grouped into two named regimes, per-regime event and session sample floors, the leave-one-session-out minimum within each regime, the strict margin and robustness support test per regime, the `general` / `regime_limited` / `unsupported` measured-scope classification, the honesty rule rejecting an unestablished `general` claim while accepting a regime-limited or unsupported result reported as itself, the precedence `invalid > thin > general-claim rejection > scope match/mismatch`, the sign and zero-crossing encoding for each regime and the total, and the closed status/reason/measured-scope vocabularies. The exercise does not calibrate a threshold, fit a parameter, run a benchmark, or compare against any commercial detector's output.

## Boundaries

[OWNER] All packets, observation ids, sessions, regimes, nets, margins, floors and reported scopes are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records (the 55/74 split) are used. This overfitting-risk exercise controls no orders or capital. The regime labels `calm` and `volatile` are synthetic bucket names, not a market-volatility definition or a supervised regime detector.
[EXCHANGE] No exchange protocol, contract economics or tick arithmetic is asserted; nets and margins are `[OWNER]` integer-cent fixture units. The ES point value of 5000 cents and the 1250/250 outright/spread tick split recorded in BASELINE.md are `[OWNER]`/`[EXCHANGE]` and are not exercised here, and are never attributed to E03.
[VENDOR] Flow42, TTW, Bookmap and Rithmic behaviour is not asserted, approximated or compared; a behavioural reference is conceptual only, no vendor artifact is an oracle, and no quantitative comparison or claim of superiority over any commercial reference is made or graded.
[EMPIRICAL] No measured effect size, standard error, distribution, threshold calibration or market frequency is supplied; `min_events`, `min_sessions` and `margin_cents` are per-packet inputs, not measured constants. No claim is made about whether any real trading rule is regime-dependent.
[HYPOTHESIS] That evaluating a rule in each and both regimes is a valid screen for regime-limited overfitting, that strict margin and leave-one-session-out robustness establish a regime's support, that equality at a threshold does not establish support, that a rule supported in only one regime must be reported as regime-limited rather than general, and that a regime-limited or unsupported result reported as itself is acceptable are stated premises of this synthetic exercise; the task grades faithful application of these stated rules, not the truth of any market or vendor claim.
