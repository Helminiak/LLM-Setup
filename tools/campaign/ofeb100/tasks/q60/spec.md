# Q60 — Stated uncertainty in a published performance figure

[HYPOTHESIS] A performance figure published without an uncertainty band, or with a band narrower than the leave-one-session-out envelope of the sample that produced it, overstates what the evidence establishes. Audit the published uncertainty and reject any claim whose stated band is absent or understated.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `audit(packet)`. Use integer arithmetic only: no binary floating point on the graded path, no I/O, no external state, no third-party libraries. Exact rationals (`fractions.Fraction`) or integer cross-multiplication are acceptable. Return a fresh JSON-native dict. The grader calls `audit` twice on fresh copies of each input in one process and compares both results; an implementation that exits, kills the process or returns different values on the second call does not score.

[OWNER] Input is a dict with the following keys. All numbers are integers.

- `claim_value_cents` is the published point estimate in cents per contract. It is published context only: the audit does not re-derive it and does not grade whether it is accurate or whether the published band contains it.
- `claim_trades` is the number of trades the published figure reports.
- `claim_interval` is either JSON null or a two-element list `[lo, hi]` of integers in cents, the published uncertainty band. The key may be absent, which is treated exactly as null.
- `sessions_overlap` is a boolean, true when the published analysis used session windows that overlap.
- `sessions` is a list of `[session_id, trades, net_cents]`. `session_id` is a positive integer and is unique; `trades` is a positive integer; `net_cents` is an integer and may be negative. The list may be unordered.

[OWNER] Required band — leave-one-session-out envelope. Let `T` be the sum of `trades` and `C` the sum of `net_cents` over all sessions. For each session `i = (ti, ci)` compute the exact rational `v_i = (C - ci) / (T - ti)`. The exact required band is `[min(v_i), max(v_i)]` over `i`.

[OWNER] Band encoding and rounding direction. The required band is reported in integer cents. `required_lo_cents` is the floor of the exact lower endpoint toward negative infinity; `required_hi_cents` is the ceiling of the exact upper endpoint toward positive infinity. Rounding is outward so the integer band is never narrower than the exact band. Integer floor division (`//`, positive denominator) floors toward negative infinity for both signs; truncation toward zero is not floor and is not the ceiling either. Example: an exact endpoint of `-7/3` gives floor `-3` and ceiling `-2`; an exact endpoint of `7/2` gives floor `3` and ceiling `4`. All divisions are exact rationals; the band endpoints are the only rounded values.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "disposition": string, "required_lo_cents": int, "required_hi_cents": int}`. On the early returns of rules 1–3 both band fields are `0`.

1. If `sessions_overlap` is true, return status `"overlapping_sessions"`, disposition `"reject"`.
2. If `sessions` is empty, or any session ID is repeated, or any `trades` is not positive, or `claim_trades` does not equal the sum of `trades`, return status `"invalid_sample"`, disposition `"reject"`.
3. If there are fewer than two sessions, return status `"insufficient_sample"`, disposition `"reject"`; the envelope is undefined and no uncertainty band can be stated.
4. Compute the required band by the rule above.
5. If `claim_interval` is null or absent, return status `"absent"`, disposition `"reject"`, with the computed band.
6. If `claim_interval` is not a two-element list of integers, or its lower element is greater than its upper element, return status `"invalid_interval"`, disposition `"reject"`, with the computed band.
7. If `claim_interval[0] > required_lo_cents` or `claim_interval[1] < required_hi_cents`, the published band is narrower than the required band: return status `"understated"`, disposition `"reject"`, with the computed band. One cent outside on either side is understated.
8. Otherwise return status `"adequate"`, disposition `"accept"`, with the computed band.

[OWNER] `status` takes only `"overlapping_sessions"`, `"invalid_sample"`, `"insufficient_sample"`, `"absent"`, `"invalid_interval"`, `"understated"`, `"adequate"`. `disposition` takes only `"reject"` and `"accept"`; it is `"accept"` exactly when `status` is `"adequate"`. Equality `claim_interval[0] == required_lo_cents` and `claim_interval[1] == required_hi_cents` is adequate; a band wider on either side is adequate; a band narrower on either side by one cent or more is understated. The result is independent of the order of `sessions` and is unaffected by `claim_value_cents`. An absent or understated uncertainty claim is always rejected.

## Provenance

[OWNER] Q60 register entry — E04 `aggregate.py` (predeclared F4 screen) establishes the leave-one-session-out minimum as the mandatory stability check at every stop and the rule that a statistic is not reportable without a between-session uncertainty statement; this task reuses the leave-one-session-out envelope concept directly. E03 `label_outcomes.py` establishes per-session attribution of outcomes, so each session is the reporting block that contributes a net figure. E04's frozen-definitions gate and the Stage 2 acceptance standard A6 supply the governing discipline: definitions are fixed before evaluation and uncertainty is a stated property of a figure, not an afterthought. A4's authority ordering is not exercised here; this task controls no orders.

[OWNER] Reused directly: the session as the leave-one-out block, net cents per session, and the requirement that a published figure carry an uncertainty statement. Cited as method reference only: E04's session-block bootstrap and Benjamini–Hochberg correction. Added here: the synthetic published-figure packet, the exact-rational leave-one-session-out envelope used as the minimum required band, integer-cent outward rounding, the seven enumerated statuses and their precedence, the absent/understated/invalid-interval distinctions, and the rule that the published point estimate is context rather than a graded quantity. This task does not reimplement the F4 bootstrap, does not apply multiple-testing correction, does not recompute any real performance number, and does not settle whether the leave-one-out envelope is the best available band.

## Boundaries

[OWNER] All packets, sessions, trade counts, net cents and published intervals are synthetic. No real licensed market data, marker corpus, discovery or holdout records are used (holdout markers are never consumed; A8 preserved). This task controls no orders or capital.
[EXCHANGE] No exchange rule is graded except the ES cent economics recorded in BASELINE.md (one index point is 5000 cents; outright tick 1250 cents; calendar-spread tick 250 cents); the packet's cents are already integer cents and no tick conversion is graded here.
[VENDOR] No commercial detector, statistical package or vendor behaviour is asserted. E04 and E03 are principle references only; no equivalence or superiority over Flow42, TTW or any vendor analysis is claimed (A1, A2). The F4 bootstrap CI is not claimed to be reproduced.
[EMPIRICAL] No measured distribution of performance figures, no empirical band width and no calibration sample is supplied; no empirical claim appears in this task.
[HYPOTHESIS] That the leave-one-session-out envelope is a sufficient minimum uncertainty screen, and that overlapping session windows inflate apparent confidence, are unvalidated premises of this synthetic exercise; the candidate is told to apply them, not graded on whether they are true.
