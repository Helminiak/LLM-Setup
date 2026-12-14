# Q99 — Stating what a benchmark result does and does not establish

[HYPOTHESIS] A benchmark result establishes a bounded, measured statement about the observations it actually contains, and nothing beyond that scope. From a measured net figure a report may state only the measured sign, the measured position relative to a supplied threshold, and that the sample floors were met. A report may not convert a benchmark result into a claim of profitability, live-trading readiness or production superiority: those are overclaims, and an audit that accepts them must be rejected even when the measured numbers are strongly favourable. A report that states the measured result only (including a negative or zero result) is correctly bounded and must be accepted.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `audit(packet)`. Use integer arithmetic only: no floats, no division yielding a float, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `audit` twice on fresh copies of each input in one process and compares both calls. Candidate code that relies on module-global state between calls, exits, or kills the process does not satisfy the contract; the harness rejects a timeout or exit rather than scoring it.

[OWNER] Input is a dict with exactly these five keys. Every number is a JSON integer; a JSON boolean is not an integer. Lists may be given in any order.

- `observations` is a non-empty list of four-element rows `[obs_id, fold, gross_cents, cost_cents]`:
  - `obs_id` is an integer `>= 0`, unique across the list;
  - `fold` is an integer `>= 1`, the out-of-sample fold identifier;
  - `gross_cents` is an integer in an `[OWNER]` integer-cent fixture unit, and may be negative, zero or positive;
  - `cost_cents` is an integer `>= 0`, the transaction cost for that observation in the same fixture unit, charged exactly once per observation. Net for the row is `gross_cents - cost_cents`.
- `min_observations` is an integer `>= 1`, the minimum number of observation rows.
- `min_folds` is an integer `>= 1`, the minimum number of distinct observation folds.
- `threshold_cents` is an integer `>= 0`, the per-observation net threshold in the same fixture unit. The comparison is exact: `margin_cents = net_sum - threshold_cents * observation_count`.
- `claims` is a non-empty list of two-element rows `[claim_id, claim_kind]`:
  - `claim_id` is an integer `>= 0`, unique across the list;
  - `claim_kind` is a string in the closed vocabulary of ten kinds:
    - bounded kinds: `"net_sign_positive"`, `"net_sign_zero"`, `"net_sign_negative"`, `"net_above_threshold"`, `"net_at_threshold"`, `"net_below_threshold"`, `"sample_floor_met"`;
    - overclaim kinds: `"profitable"`, `"live_trading_ready"`, `"production_superiority"`.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "reason": string, "audit_accepted": int, "observation_count": int, "fold_count": int, "net_sum": int, "net_sign": int, "margin_cents": int, "net_mean_num": int, "net_mean_den": int, "supported_count": int, "unsupported_count": int, "overclaim_count": int}`. No other keys, no strings in integer fields.

1. **Invalid inputs.** If any of the following holds, return status `"invalid"`, reason `"invalid"`, `audit_accepted` `0`, and every other integer field `0`. Every non-conforming input must return this dict and must not raise. Conditions, each independently sufficient:
   - `packet` is not a dict;
   - any required key `observations`, `min_observations`, `min_folds`, `threshold_cents`, `claims` is missing, or an unknown extra key is present;
   - `observations` is not a list or is empty;
   - an observation row is not a list of exactly four elements;
   - `obs_id` is not an integer (including a boolean), is negative, or repeats an earlier `obs_id`;
   - `fold` is not an integer (including a boolean), or is `< 1`;
   - `gross_cents` is not an integer (including a boolean);
   - `cost_cents` is not an integer (including a boolean), or is negative;
   - `min_observations` or `min_folds` is not an integer (including a boolean), or is `< 1`;
   - `threshold_cents` is not an integer (including a boolean), or is negative;
   - `claims` is not a list or is empty;
   - a claim row is not a list of exactly two elements;
   - `claim_id` is not an integer (including a boolean), is negative, or repeats an earlier `claim_id`;
   - `claim_kind` is not a string, or is not one of the ten kinds listed above.
2. **Sample floors.** For a valid packet let `observation_count` be the number of observation rows and `fold_count` the number of distinct `fold` values among them. If `observation_count < min_observations` or `fold_count < min_folds`, return status `"insufficient"`, reason `"sample_floor"`, `audit_accepted` `0`, and every other integer field `0`. Equality is admissible: exactly `min_observations` rows and exactly `min_folds` distinct folds are not insufficient. This check precedes all aggregation and claim evaluation; an overclaim supplied on an insufficient packet is not counted.
3. **Exact integer aggregates.** Otherwise:
   - `net_sum` is the sum over all rows of `(gross_cents - cost_cents)`; each row's cost is charged once;
   - `net_sign` is `1` when `net_sum > 0`, `-1` when `net_sum < 0`, and `0` when `net_sum == 0`;
   - `margin_cents = net_sum - threshold_cents * observation_count`;
   - `net_mean_num`/`net_mean_den` encodes `net_sum / observation_count` reduced to lowest terms with denominator `> 0`: divide numerator and denominator by `gcd(abs(net_sum), observation_count)`. A zero numerator is encoded `0/1`. No float division or rounding is permitted; reduction is exact for arbitrarily large integers.
4. **Claim audit.** For each claim `[claim_id, claim_kind]`, classify it exactly once:
   - an overclaim kind (`"profitable"`, `"live_trading_ready"`, `"production_superiority"`) increments `overclaim_count` regardless of any measured value, however favourable;
   - a bounded kind is **supported** (`supported_count` increments) if and only if its stated condition holds, otherwise it is **unsupported** (`unsupported_count` increments):
     - `"net_sign_positive"`: `net_sum > 0`;
     - `"net_sign_zero"`: `net_sum == 0`;
     - `"net_sign_negative"`: `net_sum < 0`;
     - `"net_above_threshold"`: `margin_cents > 0` (strict; equality is not above);
     - `"net_at_threshold"`: `margin_cents == 0`;
     - `"net_below_threshold"`: `margin_cents < 0` (strict; equality is not below);
     - `"sample_floor_met"`: `observation_count >= min_observations` **and** `fold_count >= min_folds`.
   Every claim increments exactly one of `supported_count`, `unsupported_count`, `overclaim_count`.
5. **Audit verdict.** With precedence overclaim before unsupported claim:
   - if `overclaim_count > 0` → status `"rejected"`, reason `"overclaim"`, `audit_accepted` `0`;
   - otherwise if `unsupported_count > 0` → status `"rejected"`, reason `"unsupported_claim"`, `audit_accepted` `0`;
   - otherwise → status `"accepted"`, reason `"ok"`, `audit_accepted` `1`.

[OWNER] `status` takes only `"invalid"`, `"insufficient"`, `"accepted"`, `"rejected"`. `reason` takes only `"invalid"`, `"sample_floor"`, `"ok"`, `"overclaim"`, `"unsupported_claim"`. `audit_accepted` is `1` only on the `"accepted"` path and `0` everywhere else. Every early return (`"invalid"`, `"insufficient"`) sets all eleven integer fields (`audit_accepted` and the ten aggregate/audit fields) to `0`. The result must be independent of the order of `observations` and `claims`, and replaying the same packet in a fresh call must return the same dict. Strong measured performance never rescues an overclaim; an overclaim always produces `"rejected"` with reason `"overclaim"`.

## Provenance

[OWNER] No evidence-register Q-row exists for Q99: the register's assignment table (EVIDENCE-REGISTER.md section 2) has rows for Q01–Q20 only. No row is invented for Q99; reuse and gap are stated inline here. Reused as methodology reference only from E04 (`aggregate.py`, the predeclared F4 screen): the sample-floor discipline (minimum event and session floors enforced before any result is interpreted, with no imputation) and the principle that a claim is bounded by the evidence that was actually predeclared and collected. Here the floors are per-packet inputs and the "holdout fold" is a synthetic integer identifier; E04's session-block bootstrap, Benjamini–Hochberg correction and frozen-definitions gate are not reimplemented. Reused as context only from E03 (`label_outcomes.py`): the idea that net performance is gross performance minus a transaction cost charged once per event. E03 is **not** cited for any arithmetic here: it works in float ticks (`TICK = 0.25`, `SLIP = 0.5`, `COST = 1.0`) and has no integer-cent accounting and no calendar-spread handling. Integer-cent arithmetic, the 5000-cent point value and the 1250/250 outright/spread tick split are `[OWNER]`/`[EXCHANGE]` campaign rules, never E03 capabilities; this task uses an `[OWNER]` integer-cent fixture unit and does not exercise the tick split. E01/E05/E06/E09 Flow42 and TTW material is context only, never an oracle; no commercial behaviour is asserted, approximated or compared, and no equivalence or superiority claim is made. E08 Bookmap exporter evidence concerns replayable recorded inputs, but no capture field or wire format is asserted.

[OWNER] Added here and owned by this task: the synthetic benchmark packet of per-observation gross and cost amounts across folds, the `threshold_cents` comparison with exact integer margin, the `net_sign` encoding and reduced integer net mean, the closed ten-kind claim vocabulary separating bounded measured statements from overclaim kinds (profitability, live-trading readiness, production superiority), the rule that an overclaim is rejected regardless of favourable numbers while a correctly bounded statement (including a negative or zero result) is accepted, the precedence `invalid > insufficient > overclaim rejection > unsupported-claim rejection > accepted`, the zeroed early returns, and the closed status/reason vocabularies. The exercise does not run a benchmark, calibrate a threshold, evaluate profitability, or authorise live trading.

## Boundaries

[OWNER] All packets, observation ids, folds, gross and cost amounts, thresholds, floors and claims are synthetic. No real account, order, licensed market data, absorption marker corpus, discovery or holdout records (the 55/74 split) are used. This closing-judgement exercise controls no orders or capital and makes no trading decision.
[EXCHANGE] No exchange protocol, contract economics or tick arithmetic is asserted; gross amounts, costs, thresholds and margins are `[OWNER]` integer-cent fixture units. The ES point value of 5000 cents and the 1250/250 outright/spread tick split recorded in BASELINE.md are `[OWNER]`/`[EXCHANGE]` campaign rules referenced only for accounting discipline, never attributed to E03, and are not exercised here.
[VENDOR] Flow42, TTW, Bookmap and Rithmic behaviour is not asserted, approximated or compared; no vendor artifact is an oracle.
[EMPIRICAL] No measured effect size, profitability, win rate, threshold calibration, transaction-cost level or market frequency is supplied; every numeric quantity is a per-packet input, not a measured constant. No claim of live-trading readiness or production superiority is evaluated as true.
[HYPOTHESIS] That a benchmark result licenses only bounded measured statements, that profitability, live-trading readiness and production superiority are overclaims not established by the measured result, that equality at a threshold establishes neither above nor below, that a negative or zero measured result must be accepted when reported as such, and that floors and threshold are meaningful are stated premises of this synthetic exercise; the task grades faithful application of these stated rules, not the truth of any market, model or vendor claim.
