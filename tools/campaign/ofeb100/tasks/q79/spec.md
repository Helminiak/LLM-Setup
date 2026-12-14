# Q79 — When the data cannot distinguish two explanations

[HYPOTHESIS] Two candidate explanations for an observed ES price move can both fit every measurement available at the assessment time. Where the evidence excludes neither, the correct verdict is that they are indistinguishable: choosing one by preference, prior, plausibility or ordering is a guess. Where an explanation is contradicted by an available observation it must be excluded, and the contradicting observation named.

## Contract

[OWNER] Return exactly one ```python fenced block containing a Python 3 module defining `assess(packet)`. Use integer arithmetic only: no floats, no I/O, no external state, no third-party libraries. Return a fresh JSON-native dict. The grader calls `assess` twice on fresh copies of each input in one process and compares both calls.

[OWNER] Input is a dict with the following keys. All numbers are integers. Lists may be unordered.

- `leg` is `"outright"` or `"calendar_spread"`; any other value is unknown.
- `contracts` is the positive integer number of contracts the position holds.
- `as_of` is the integer assessment time, `as_of >= 0`.
- `move_ticks` is the signed integer observed price move, in ticks of `leg`.
- `observations` is a list of `[feature_id, observed_value, observed_at]`. `feature_id` is a positive unique integer, `observed_value` is a signed integer measurement, and `observed_at >= 0` is the integer time the measurement became available. Observations may be empty.
- `explanations` is a list of `[explanation_id, predictions]`. `explanation_id` is a positive unique integer; `predictions` is a list, possibly empty, of `[feature_id, predicted_value]` where `feature_id` is a positive integer naming a feature at most once within that explanation and `predicted_value` is a signed integer prediction for it. `explanations` is non-empty.

[EXCHANGE] ES contract economics as used by this task: one index point is 5000 cents; the outright minimum tick is 0.25 points = 1250 cents; the calendar-spread minimum tick is 0.05 points = 250 cents. `tick_cents` is 1250 for `leg = "outright"` and 250 for `leg = "calendar_spread"`.

[OWNER] Causal admissibility. An observation is admissible at `as_of` only when `observed_at <= as_of`. An observation with `observed_at > as_of` has not yet become available at the assessment time and is ignored entirely: it neither supports nor excludes any explanation, its feature counts as unobserved, and a prediction about that feature is untestable. `observed_at == as_of` is admissible.

[OWNER] Explanation assessment. For one explanation, a prediction `[feature_id, predicted_value]` is tested only when its feature has an admissible observation; otherwise it is untestable and cannot exclude the explanation. A tested prediction matches when `predicted_value` equals the observed value and mismatches otherwise. The explanation's verdict is `"excluded"` if it has at least one mismatch; otherwise it is `"consistent"`. A prediction about an unobserved, unavailable or unknown feature never excludes. An explanation with no predictions is consistent with whatever the evidence shows, but it has no tested prediction and therefore is never confirmed by that evidence.

[OWNER] Apply these rules in order. Return exactly `{"status": string, "assessments": list, "survivors": list, "pairs": list, "excluded_count": int, "admissible_features": int, "tested_predictions": int, "move_cents": int, "position_pnl_cents": int}`. For each early return every integer field is 0 and every list is empty.

1. If `contracts <= 0`, or `as_of < 0`, or `explanations` is empty, or any `explanation_id <= 0`, or any observation `feature_id <= 0`, or any prediction `feature_id <= 0`, or any `observed_at < 0`, or any `explanation_id` is duplicated, or any observation `feature_id` is duplicated, or a `feature_id` appears twice in one explanation's predictions, return status `"invalid"`.
2. If `leg` is neither `"outright"` nor `"calendar_spread"`, return status `"unknown_leg"`.

[OWNER] Otherwise every explanation is assessed. `assessments` is `[[explanation_id, verdict, witness_feature_id, witness_predicted, witness_observed], ...]` sorted ascending by `explanation_id`, one entry per explanation, none dropped and none repeated. The `verdict` vocabulary is exactly `"consistent"` and `"excluded"`. For a `"consistent"` explanation the remaining three fields are 0. For an `"excluded"` explanation the witness is the mismatch with the smallest mismatching `feature_id`; `witness_feature_id` is that feature, `witness_predicted` is the explanation's predicted value for it and `witness_observed` is the admissible observed value that contradicted it.

[OWNER] `survivors` is the ascending list of `explanation_id` values with verdict `"consistent"`. `excluded_count` is the number of explanations with verdict `"excluded"`. `pairs` lists every unordered pair `[a, b]` of survivors with `a < b`, in ascending lexicographic order; it is empty when fewer than two explanations survive. `admissible_features` is the number of admissible observations. `tested_predictions` is the total number of prediction-feature pairs across all explanations that were tested against an admissible observation.

[OWNER] `status` takes only `"invalid"`, `"unknown_leg"`, `"all_excluded"`, `"indistinguishable"`, `"identified"`, `"unconfirmed"`, with precedence: the numbered rules above first (`"invalid"` before `"unknown_leg"`), then by the survivor count and matched count below.

- `"all_excluded"` if no explanation is consistent.
- `"indistinguishable"` if two or more explanations are consistent. No explanation is selected, ranked or preferred when more than one survives; an arbitrary tie-break to `"identified"` is wrong.
- `"identified"` if exactly one explanation is consistent and at least one of its predictions was tested and matched.
- `"unconfirmed"` if exactly one explanation is consistent and it had no tested prediction that matched (it made no predictions, or only untestable ones). Being unfalsified is not being confirmed.

[OWNER] `move_cents = move_ticks * tick_cents`; `position_pnl_cents = move_cents * contracts`. Both are exact integer cents; a negative `move_ticks` produces negative cents. The result is independent of the order of `observations`, `explanations` and `predictions` in the input. Using an observation with `observed_at > as_of` to exclude or support an explanation is never accepted.

## Provenance

[OWNER] Q79 builds on the existing register without inventing a vendor explanation-attribution protocol. Reused directly: E02 `flow_engine.py` — every observation is stamped on the causal clock that produced it and is evaluated point-in-time, reused here as the rule that only observations admissible at `as_of` may support or exclude an explanation. E03 `label_outcomes.py` — integer ticks and exact integer cents accounting, reused as the rule that tick-to-cent conversion is exact integer multiplication by the leg's tick value. E04 `aggregate.py` — causal definitions are fixed before evaluation, and an effect is not accepted without discriminating evidence (its sample floors and leave-one-session-out minimum are the established form of that rule), reused here as the rule that absence of a contradiction is not confirmation and that a single unfalsified candidate is `"unconfirmed"` rather than `"identified"`. From E01 and E05, the Flow.42 comparison matrix and theory of operation are used as an epistemic-status reference only: the register records components as DIRECT, PARTIAL, CUSTOM or not built, and that a commercial classifier's output is a behavioural reference rather than ground truth, so no vendor classifier is asserted here and our consistency test is not presented as reproducing any vendor's attribution. No contribution is drawn from E06–E10; the register carries no verified vendor protocol for attributing an ES price move to candidate explanations, and that gap is recorded rather than filled with a claim.

[OWNER] Added here, and owned by this task rather than presented as market behaviour: the synthetic observation/explanation/prediction ledger contract, the `as_of` admissibility rule with `observed_at == as_of` admissible and `observed_at > as_of` ignored, the rule that only observed predictions are testable (unobserved, later or unknown features never exclude), the closed verdict and status vocabularies with explicit precedence, the distinguished states `"indistinguishable"`, `"identified"`, `"unconfirmed"` and `"all_excluded"`, the smallest-feature-id witness rule, the survivor and pair encodings, and the exact integer-cent move and position P&L. The exercise does not assign likelihoods or priors, does not estimate which explanation is true in any market, and does not implement any vendor attribution detector.

## Boundaries

[OWNER] All packets, features, observations, explanations, predictions, times and tick values are synthetic. No real licensed market data, vendor feed, absorption marker corpus, discovery or holdout records are used. This task controls no orders or capital.
[EXCHANGE] ES point value, outright minimum tick and calendar-spread minimum tick follow the CME ES contract specification recorded in BASELINE.md; the tick-to-cent factors 5000 (point), 1250 (outright) and 250 (calendar spread) are derived from that table. No exchange rule about attribution of price moves, or about what evidence is sufficient to distinguish market explanations, is asserted.
[VENDOR] No commercial attribution classifier, Flow.42 component, TTW detector, Bookmap or Rithmic behaviour is asserted or approximated; the register records no verified vendor explanation-attribution protocol in E01–E10. No equivalence or superiority claim is made.
[EMPIRICAL] No measured discrimination rate, feature distribution, base rate of either explanation, or prevalence of indistinguishable cases in our data is supplied; `observed_at`, `as_of` and the feature values are per-packet inputs, not calibrated constants.
[HYPOTHESIS] That an observed move admits a finite list of candidate explanations, that each makes exact integer predictions about named features, that exact equality between a tested prediction and an admissible observation is the fit criterion, that a contradiction excludes while silence does not, and that two unfalsified candidates are equally supported are unvalidated premises of this synthetic exercise; the task grades only faithful application of those stated rules, not whether any explanation is the actual cause of a real ES move.
